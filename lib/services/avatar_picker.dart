import 'dart:typed_data';

import 'avatar_picker_stub.dart'
    if (dart.library.js_interop) 'avatar_picker_web.dart'
    as impl;

Future<Uint8List?> pickAvatarImageBytes() => impl.pickAvatarImageBytes();
