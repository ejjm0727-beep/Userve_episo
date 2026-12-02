// 앱 자동 검사(app-ci)의 flutter test 단계용 기본 테스트.
// 화면 테스트는 기능이 정리되면 추가한다.

import 'package:episo/data.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('녹음 시간을 mm:ss 로 표시한다', () {
    expect(fmt(0), '00:00');
    expect(fmt(72), '01:12');
    expect(fmt(300), '05:00');
  });
}
