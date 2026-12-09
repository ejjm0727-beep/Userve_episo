import 'api_client.dart';

/// 약관 항목 한 개. `label`·`description`은 서버가 내려 주는 문구를 그대로 쓴다.
class Agreement {
  final String key, label, description;
  final bool required, agreed;
  const Agreement(this.key, this.label, this.description, this.required, [this.agreed = false]);

  factory Agreement.fromJson(Map<String, dynamic> j) => Agreement(
        j['key'] as String,
        (j['label'] ?? '') as String,
        (j['description'] ?? '') as String,
        j['required'] == true,
        j['agreed'] == true,
      );
}

/// 계정 · 약관 · 프로필 (server/docs/app-guide.md §1~3)
class AccountApi {
  AccountApi._();
  static final ApiClient _c = ApiClient.instance;

  /// 약관 문서가 바뀔 때마다 팀에서 정해 올리는 값 [추후 협의]
  static const termsVersion = '2026-12';

  /// 내 정보: `display_name`, `photo_url`, `profile_completed` …
  static Future<Map<String, dynamic>> me() async => (await _c.get('/v1/me')) as Map<String, dynamic>;

  /// 약관 항목 7개와 필수 항목 완료 여부
  static Future<({List<Agreement> items, bool allRequiredAgreed})> agreements() async {
    final j = (await _c.get('/v1/me/agreements')) as Map<String, dynamic>;
    return (
      items: [for (final e in (j['items'] as List)) Agreement.fromJson(e as Map<String, dynamic>)],
      allRequiredAgreed: j['all_required_agreed'] == true,
    );
  }

  /// 동의·철회 기록. 보낸 항목만 바뀐다(`false` = 철회). 필수 항목이 모두 동의됐으면 `true`.
  static Future<bool> saveAgreements(Map<String, bool> items) async {
    final j = (await _c.put('/v1/me/agreements', body: {'version': termsVersion, 'items': items})) as Map<String, dynamic>;
    return j['all_required_agreed'] == true;
  }

  /// 이름 (1~12자)
  static Future<void> saveName(String name) => _c.put('/v1/me/profile', body: {'display_name': name});

  /// 프로필 사진 (JPG·PNG·WEBP, 10MB 이하). 돌려주는 `photo_url`은 경로이므로 [ApiClient.url]로 붙여 쓴다.
  static Future<String?> uploadPhoto(String filePath) async {
    final j = (await _c.upload('PUT', '/v1/me/photo', filePath: filePath)) as Map<String, dynamic>;
    return j['photo_url'] as String?;
  }
}
