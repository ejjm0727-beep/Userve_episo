/// 앱 설정값. 서버 주소는 코드에 직접 쓰지 않고 실행할 때 주입합니다.
///
/// 사용법:
///   1) `env.example.json`을 복사해서 `env.json`을 만들고 값을 채웁니다. (env.json은 .gitignore 에 등록되어 git에 올라가지 않습니다)
///   2) `flutter run --dart-define-from-file=env.json`
///
/// 앱은 백엔드만 부릅니다. AI 서버 주소와 팀 키(TEAM_KEY)는 앱에 넣지 않습니다.
class AppConfig {
  /// 백엔드 주소 (끝의 `/`는 없어도 됨). 비어 있으면 서버 없이 예시 데이터로 동작합니다.
  static const String apiBaseUrl = String.fromEnvironment('API_BASE_URL');

  static bool get hasServer => apiBaseUrl.trim().isNotEmpty;
}
