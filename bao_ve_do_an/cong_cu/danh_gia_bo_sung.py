"""Đánh giá bổ sung trên tập kiểm tra Phú Hòa (chỉ đọc mô hình, không huấn luyện lại).

Thêm phương pháp tham chiếu "cùng giờ hôm trước" (giá trị 24 giờ trước) và đánh giá lại khi bỏ 16 mẫu kiểm tra
đầu tiên chồng lấn với tập huấn luyện. Kết quả ghi vào bao_ve_do_an/cong_cu/ket_qua_bo_sung.json.
Chạy: python bao_ve_do_an/cong_cu/danh_gia_bo_sung.py
"""
import os, sys, json, math
import numpy as np, joblib
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); ML = os.path.join(ROOT, "backend", "ml"); sys.path.insert(0, ML)
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
import train_model as tm
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import keras
raw = tm.load_from_csv(os.path.join(ML, "phu_hoa_tdm_45d.csv"))
hourly = tm.clean_and_resample_hourly(raw)
X, y = tm.build_contiguous_windows(hourly, 12, 5)
print("hours", int(hourly.notna().sum()), "first", hourly.index[0], "last", hourly.index[-1], "windows", len(X), "na", int(hourly.isna().sum()))
split = int(len(X)*0.8)
vals = hourly.to_numpy()
# chỉ số giờ đầu ra của mẫu i: i+12..i+16 (chuỗi liên tục, không gap)
assert hourly.isna().sum()==0
idx = np.arange(len(X))
sc = joblib.load(os.path.join(ML, "scaler.pkl"))
def pred(path, Xs):
    m = keras.models.load_model(path, compile=False)
    p = m.predict(sc.transform(Xs.reshape(-1,1)).reshape(len(Xs),12,1), verbose=0)
    return sc.inverse_transform(p.reshape(-1,1)).reshape(len(Xs),5)
def blk(t,p):
    t=t.reshape(-1); p=p.reshape(-1); e=np.abs(t-p)
    return dict(mae=round(float(mean_absolute_error(t,p)),2), rmse=round(math.sqrt(mean_squared_error(t,p)),2), r2=round(float(r2_score(t,p)),2), le2=round(100*float((e<=2).mean()),1), n=int(t.size))
out={}
for name, start in (("full", split), ("purged", split+16)):
    Xt, yt, it = X[start:], y[start:], idx[start:]
    preds = {
      "lstm_ft": pred(os.path.join(ML,"heat_index_lstm.keras"), Xt),
      "lstm_pre": pred(os.path.join(ML,"heat_index_lstm_pretrained.keras"), Xt),
      "persistence": np.repeat(Xt[:,-1:],5,axis=1),
      # cùng giờ hôm trước: giờ đích i+12+k -> giá trị giờ i+12+k-24
      "seasonal24": np.stack([vals[it+12+k-24] for k in range(5)],axis=1),
    }
    assert (it+12-24).min()>=0
    out[name]={k:dict(overall=blk(yt,p), per_h=[blk(yt[:,h],p[:,h]) for h in range(5)]) for k,p in preds.items()}
    out[name]["n_samples"]=len(Xt)
json.dump(out, open(os.path.join(ROOT, "bao_ve_do_an", "cong_cu", "ket_qua_bo_sung.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=1)
for name in out:
    print(name, out[name]["n_samples"])
    for k in ("lstm_ft","lstm_pre","persistence","seasonal24"):
        o=out[name][k]; print(" ",k,o["overall"],[ (h["mae"],h["r2"]) for h in o["per_h"]])
