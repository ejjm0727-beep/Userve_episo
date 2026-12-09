import 'package:flutter/material.dart';

class Friend {
  final String id, name, handle, initials;
  final Color color;
  final String? photoUrl; // 서버의 /v1/users/{id}/photo 경로 (토큰 헤더 필요)
  const Friend(this.id, this.name, this.handle, this.color, this.initials, {this.photoUrl});
}

const friends = [
  Friend('soyeon', '박소연', '@soyeon.zip', Color(0xFFFFF9C7), '소'),
  Friend('minji', '김민지', '@minz.log', Color(0xFFDDCCFA), '민'),
  Friend('jihoon', '이지훈', '@hooniverse', Color(0xFFE9FF91), '훈'),
];
const yuna = Friend('yuna', '최유나', '@yunarchive', Color(0xFFFFF9C7), '유');
const allFriends = [...friends, incomingFriend, yuna];
const groupBase = {
  'mangwon': ['soyeon', 'minji'],
  'hangang': ['soyeon', 'minji', 'jihoon'],
  'lunch': ['jihoon', 'minji', 'seojun'],
};
const incomingFriend =
    Friend('seojun', '오서준', '@jun.oh', Color(0xFFDCE5FF), '준');

class Episode {
  final int no;
  final String title, date;
  final Color accent;
  final String? id; // 서버 회차 id
  const Episode(this.no, this.title, this.date, this.accent, {this.id});
}

const baseEpisodes = [
  Episode(3, '우산 하나, 마음은 셋', '6월 14일', Color(0xFFCDB7F5)),
  Episode(2, '새벽 두 시의 떡볶이', '5월 28일', Color(0xFFE8FF79)),
  Episode(1, '우리의 첫 캠핑 대참사', '4월 12일', Color(0xFFFFF8BE)),
];
const hangangEpisodes = [
  Episode(2, '노을 아래 천천히', '6월 8일', Color(0xFFF7B8D2)),
  Episode(1, '벚꽃길에서 생긴 일', '3월 30일', Color(0xFFFFD8E8)),
];
const lunchEpisodes = [
  Episode(5, '마지막 한입의 주인', '6월 12일', Color(0xFFFFE58A)),
  Episode(4, '비빔밥 대통합 작전', '5월 31일', Color(0xFFF7D56B)),
  Episode(3, '김치찌개냐 파스타냐', '5월 14일', Color(0xFFFFD99A)),
  Episode(2, '예약 없는 맛집 도전기', '4월 25일', Color(0xFFFFEAB0)),
  Episode(1, '첫 점심 원정', '4월 3일', Color(0xFFFFF0B8)),
];

class BookDetail {
  final String name;
  final List<String> headline;
  final int memberCount, coverIndex;
  const BookDetail(this.name, this.headline, this.memberCount, this.coverIndex);
}

const archiveBookDetails = {
  'mangwon': BookDetail('망원동 삼총사', ['비만 오면', '더 신나는 사람들'], 3, 0),
  'hangang': BookDetail('한강 산책부', ['천천히 걸으며', '쌓아 온 이야기'], 4, 1),
  'lunch': BookDetail('점심 원정대', ['오늘의 메뉴도', '우리답게 정복 완료'], 4, 2),
};

class SceneItem {
  final int id;
  final String time, title, quote, why;
  const SceneItem(this.id, this.time, this.title, this.quote, this.why);
}

const scenes = [
  SceneItem(0, '03:18–04:02', '비 오는 날의 우산 작전', '“분명 셋이 들어갈 수 있다며?”\n“마음만은 가능했지.”',
      '서로 젖으면서도 웃음을 멈추지 못한 순간이라 추천했어요.'),
  SceneItem(1, '06:41–07:20', '소연이의 완벽한 길 찾기',
      '“여기가 지름길이야.”\n“근데 왜 아까 그 편의점이 또 보여?”', '자신만만한 말과 반전이 자연스럽게 이어져 재미있는 장면이에요.'),
  SceneItem(2, '08:05–08:52', '십 년 뒤에도 오늘처럼',
      '“그때도 이렇게 모일까?”\n“그럼, 우산은 더 큰 걸로 사자.”', '오늘의 농담이 오래 함께하자는 약속으로 이어진 따뜻한 순간이에요.'),
];

class ComicStyle {
  final String name, desc, image;
  const ComicStyle(this.name, this.desc, this.image);
}

const comicStyles = [
  ComicStyle('레트로 애니툰', '따뜻한 필름 색감과 클래식한 선', 'styles/retro-anime.png'),
  ComicStyle('키치 낙서툰', '크레용 질감과 발랄한 낙서', 'styles/kitsch-doodle.png'),
  ComicStyle('3D 애니툰', '입체적인 캐릭터와 포근한 조명', 'styles/3d-anime.png'),
];

class PanelData {
  final String scene, who, text;
  const PanelData(this.scene, this.who, this.text);
}

const panelData = [
  PanelData('rain', '민지', '비 온다! 우산 있는 사람?'),
  PanelData('umbrella', '소연', '내 우산에 셋 다 들어와!'),
  PanelData('splash', '지훈', '분명 셋이 가능하다며?'),
  PanelData('laugh', '소연', '마음만은 가능했지!'),
];

class GroupSummary {
  final String id, name;
  final int members;
  final String icon;
  final Color accent;
  final bool hasActivity;
  final List<String> headline; // 서버 모임의 표지 문구
  final int coverIndex;
  const GroupSummary(this.id, this.name, this.members, this.icon, this.accent, this.hasActivity,
      {this.headline = const [], this.coverIndex = 0});
}

String fmt(int s) =>
    '${(s ~/ 60).toString().padLeft(2, '0')}:${(s % 60).toString().padLeft(2, '0')}';
