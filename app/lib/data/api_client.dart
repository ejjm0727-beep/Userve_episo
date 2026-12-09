import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart' show MediaType;

import '../config.dart';

/// 서버는 audio/·image/ 형식만 받는다. 확장자로 형식을 알려 줘야 한다. (안 쓰면 octet-stream 이라 400)
MediaType _typeOf(String name) {
  final p = name.toLowerCase();
  if (p.endsWith('.m4a')) return MediaType('audio', 'mp4');
  if (p.endsWith('.mp3')) return MediaType('audio', 'mpeg');
  if (p.endsWith('.wav')) return MediaType('audio', 'wav');
  if (p.endsWith('.png')) return MediaType('image', 'png');
  if (p.endsWith('.webp')) return MediaType('image', 'webp');
  if (p.endsWith('.jpg') || p.endsWith('.jpeg')) return MediaType('image', 'jpeg');
  return MediaType('application', 'octet-stream');
}

/// 서버가 돌려준 오류. 응답은 항상 `{"error":{"code","message"}}` 모양이고,
/// 화면에는 [message]를 그대로 보여 주면 된다. (server/docs/app-guide.md §9)
class ApiException implements Exception {
  final int status;
  final String code;
  final String message;
  const ApiException(this.status, this.code, this.message);

  bool get isNetwork => status == 0;

  @override
  String toString() => 'ApiException($status $code): $message';
}

/// 백엔드 호출 공통 창구.
///
/// - 첫 실행 때 무작위 `device_id`를 만들어 보안 저장소에 두고, `POST /v1/auth/device`로 토큰을 받는다.
/// - 모든 요청에 `Authorization: Bearer <토큰>`을 붙인다.
/// - 401이 오면 같은 `device_id`로 토큰을 다시 받아 한 번만 재시도한다.
class ApiClient {
  ApiClient._();
  static final ApiClient instance = ApiClient._();

  static const _kDeviceId = 'episo.device_id';
  static const _kToken = 'episo.access_token';
  static const _timeout = Duration(seconds: 30);
  static const _uploadTimeout = Duration(minutes: 5);

  final FlutterSecureStorage _store = const FlutterSecureStorage();
  final http.Client _http = http.Client();
  String? _token;
  Future<String>? _signingIn;

  /// 서버 주소가 설정돼 있는지. 없으면 앱은 예시 데이터로만 동작한다.
  bool get enabled => AppConfig.hasServer;

  String get baseUrl {
    final b = AppConfig.apiBaseUrl.trim();
    return b.endsWith('/') ? b.substring(0, b.length - 1) : b;
  }

  /// `photo_url`처럼 `/v1/...`로 시작하는 경로를 전체 주소로.
  String url(String path) => path.startsWith('http') ? path : '$baseUrl$path';

  Uri _uri(String path, [Map<String, dynamic>? query]) {
    final u = Uri.parse(url(path));
    if (query == null || query.isEmpty) return u;
    return u.replace(queryParameters: {
      ...u.queryParameters,
      for (final e in query.entries)
        if (e.value != null) e.key: '${e.value}',
    });
  }

  // ── 기기 계정 · 토큰 ─────────────────────────────────────────────

  String _newDeviceId() {
    final r = Random.secure();
    final b = List<int>.generate(16, (_) => r.nextInt(256));
    b[6] = (b[6] & 0x0f) | 0x40; // UUID v4
    b[8] = (b[8] & 0x3f) | 0x80;
    final h = b.map((x) => x.toRadixString(16).padLeft(2, '0')).join();
    return '${h.substring(0, 8)}-${h.substring(8, 12)}-${h.substring(12, 16)}-${h.substring(16, 20)}-${h.substring(20)}';
  }

  /// 로그인 상태를 만든다. 이미 토큰이 있으면 저장된 것을 쓰고, 없으면 새로 받는다.
  /// 처음 만든 계정이면 `true`(약관 → 프로필 화면으로), 아니면 `false`.
  Future<bool> ensureSignedIn() async {
    final saved = _token ?? await _store.read(key: _kToken);
    if (saved != null && saved.isNotEmpty) {
      _token = saved;
      return false;
    }
    final res = await _signIn();
    return res.isNew;
  }

  Future<({String token, bool isNew})> _signIn() async {
    var deviceId = await _store.read(key: _kDeviceId);
    if (deviceId == null || deviceId.length < 8) {
      deviceId = _newDeviceId();
      await _store.write(key: _kDeviceId, value: deviceId);
    }
    final body = await _send('POST', '/v1/auth/device', body: {'device_id': deviceId}, auth: false) as Map<String, dynamic>;
    final token = body['access_token'] as String;
    _token = token;
    await _store.write(key: _kToken, value: token);
    return (token: token, isNew: body['is_new'] == true);
  }

  /// 같은 기기 ID로 토큰을 다시 받는다. 동시에 여러 요청이 401을 받아도 한 번만 부른다.
  Future<String> _refreshToken() => _signingIn ??= _signIn().then((r) => r.token).whenComplete(() => _signingIn = null);

  Future<String> _bearer() async {
    final t = _token ?? await _store.read(key: _kToken);
    if (t != null && t.isNotEmpty) return _token = t;
    return _refreshToken();
  }

  /// 로그아웃·탈퇴 뒤 저장된 토큰과 기기 ID를 지운다.
  Future<void> clearSession() async {
    _token = null;
    await _store.delete(key: _kToken);
    await _store.delete(key: _kDeviceId);
  }

  /// 사진·음성 샘플처럼 토큰 헤더가 필요한 파일 요청에 쓴다.
  /// (CachedNetworkImage의 httpHeaders 등) — 토큰이 아직 없으면 [ensureSignedIn]을 먼저 부른다.
  Map<String, String> get authHeaders => {if (_token != null) 'Authorization': 'Bearer $_token'};

  // ── 요청 ────────────────────────────────────────────────────────

  Future<dynamic> get(String path, {Map<String, dynamic>? query}) => _request('GET', path, query: query);
  Future<dynamic> post(String path, {Object? body}) => _request('POST', path, body: body);
  Future<dynamic> put(String path, {Object? body}) => _request('PUT', path, body: body);
  Future<dynamic> patch(String path, {Object? body}) => _request('PATCH', path, body: body);
  Future<dynamic> delete(String path) => _request('DELETE', path);

  /// 파일 올리기(multipart). [filePath]를 쓰면 파일을 통째로 메모리에 올리지 않고 흘려 보낸다.
  Future<dynamic> upload(
    String method,
    String path, {
    String field = 'file',
    String? filePath,
    Uint8List? bytes,
    String filename = 'file',
    Map<String, String>? fields,
  }) {
    assert((filePath != null) != (bytes != null), 'filePath 또는 bytes 중 하나만');
    return _request(method, path, upload: (req) async {
      if (fields != null) req.fields.addAll(fields);
      req.files.add(filePath != null
          ? await http.MultipartFile.fromPath(field, filePath, contentType: _typeOf(filePath))
          : http.MultipartFile.fromBytes(field, bytes!, filename: filename, contentType: _typeOf(filename)));
    });
  }

  /// 응답이 JSON이 아니라 파일(wav 등)인 요청. 404 등은 [ApiException].
  Future<Uint8List> download(String path) async {
    final res = await _raw(() async => _http.get(_uri(path), headers: await _headers()).timeout(_timeout));
    return res.bodyBytes;
  }

  Future<Map<String, String>> _headers({bool auth = true, bool json = false}) async => {
        'Accept': 'application/json',
        if (json) 'Content-Type': 'application/json',
        if (auth) 'Authorization': 'Bearer ${await _bearer()}',
      };

  Future<dynamic> _request(String method, String path,
      {Map<String, dynamic>? query, Object? body, Future<void> Function(http.MultipartRequest)? upload}) async {
    try {
      return await _send(method, path, query: query, body: body, upload: upload);
    } on ApiException catch (e) {
      if (e.status != 401) rethrow;
      await _refreshToken(); // 같은 기기 ID → 같은 계정의 새 토큰
      return _send(method, path, query: query, body: body, upload: upload);
    }
  }

  Future<dynamic> _send(String method, String path,
      {Map<String, dynamic>? query,
      Object? body,
      bool auth = true,
      Future<void> Function(http.MultipartRequest)? upload}) async {
    final res = await _raw(() async {
      if (upload != null) {
        final req = http.MultipartRequest(method, _uri(path, query))..headers.addAll(await _headers(auth: auth));
        await upload(req);
        return http.Response.fromStream(await _http.send(req).timeout(_uploadTimeout));
      }
      final req = http.Request(method, _uri(path, query))..headers.addAll(await _headers(auth: auth, json: body != null));
      if (body != null) req.body = jsonEncode(body);
      return http.Response.fromStream(await _http.send(req).timeout(_timeout));
    });
    if (res.bodyBytes.isEmpty) return null; // 204
    return jsonDecode(utf8.decode(res.bodyBytes));
  }

  Future<http.Response> _raw(Future<http.Response> Function() call) async {
    if (!enabled) throw const ApiException(0, 'NO_SERVER', '서버 주소가 설정되지 않았어요.');
    final http.Response res;
    try {
      res = await call();
    } on TimeoutException {
      throw const ApiException(0, 'TIMEOUT', '서버가 응답하지 않아요. 잠시 뒤 다시 시도해 주세요.');
    } on http.ClientException {
      throw const ApiException(0, 'NETWORK', '서버에 연결하지 못했어요. 인터넷 연결을 확인해 주세요.');
    }
    if (res.statusCode >= 200 && res.statusCode < 300) return res;
    throw _parseError(res);
  }

  ApiException _parseError(http.Response res) {
    try {
      final e = (jsonDecode(utf8.decode(res.bodyBytes)) as Map)['error'] as Map;
      return ApiException(res.statusCode, '${e['code']}', '${e['message']}');
    } catch (_) {
      return ApiException(res.statusCode, 'HTTP_${res.statusCode}', '문제가 생겼어요. 잠시 뒤 다시 시도해 주세요.');
    }
  }
}
