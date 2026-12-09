import 'package:flutter/material.dart';
import 'data.dart';
import 'data/social_api.dart';
import 'state.dart';
import 'theme.dart';
import 'widgets.dart';

Future<void> episoDialog(BuildContext context,
    {required String title, String? body, Widget? content, List<Widget> actions = const [], bool tail = true}) {
  return showGeneralDialog(
    context: context,
    barrierDismissible: true,
    barrierLabel: 'close',
    barrierColor: const Color(0x88241C2B),
    transitionDuration: const Duration(milliseconds: 220),
    transitionBuilder: (c, a, _, child) => FadeTransition(
        opacity: a,
        child: ScaleTransition(scale: Tween(begin: 0.94, end: 1.0).animate(CurvedAnimation(parent: a, curve: Curves.easeOut)), child: child)),
    pageBuilder: (c, _, __) => Center(
      child: Column(mainAxisSize: MainAxisSize.min, children: [
       Material(
        color: Colors.transparent,
        child: Container(
          width: 330,
          constraints: const BoxConstraints(maxHeight: 520),
          padding: const EdgeInsets.fromLTRB(24, 26, 24, 22),
          decoration: BoxDecoration(
              color: const Color(0xFFFFFBEA),
              borderRadius: BorderRadius.circular(32),
              border: Border.all(color: const Color(0xFFD5C1EF), width: 1.5),
              boxShadow: const [BoxShadow(color: Color(0x382A1E3A), blurRadius: 50, offset: Offset(0, 20))]),
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(title, textAlign: TextAlign.center, style: noto(17, w: FontWeight.w700)),
            if (body != null) ...[
              const SizedBox(height: 10),
              Text(body, textAlign: TextAlign.center, style: noto(12, color: C.muted, height: 1.65)),
            ],
            if (content != null) ...[const SizedBox(height: 14), Flexible(child: content)],
            const SizedBox(height: 18),
            ...actions,
          ]),
        ),
      ),
      if (tail) const CustomPaint(size: Size(22, 12), painter: _DlgTail()),
      ]),
    ),
  );
}

class _DlgTail extends CustomPainter {
  const _DlgTail();
  @override
  void paint(Canvas c, Size s) => BubbleTail(const Color(0xFFFFFBEA), const Color(0xFFD5C1EF)).paint(c, s);
  @override
  bool shouldRepaint(_) => false;
}

Widget dlgBtn(BuildContext c, String t, VoidCallback onTap, {bool primary = true, bool danger = false}) => Padding(
      padding: const EdgeInsets.only(top: 8),
      child: Btn(t, kind: danger ? BtnKind.danger : (primary ? BtnKind.primary : BtnKind.secondary), onTap: onTap),
    );

class _UpTail extends CustomPainter {
  const _UpTail();
  @override
  void paint(Canvas c, Size s) {
    const fill = Color(0xFFFFFDF0), line = Color(0xFFD5C1EF);
    final p = Path()..moveTo(0, s.height)..lineTo(s.width / 2, 0.8)..lineTo(s.width, s.height);
    c.drawPath(p, Paint()..color = fill);
    c.drawPath(p, Paint()..color = line..style = PaintingStyle.stroke..strokeWidth = 1.3);
    c.drawLine(const Offset(1.6, 10.2), Offset(s.width - 1.6, 10.2), Paint()..color = fill..strokeWidth = 3);
  }

  @override
  bool shouldRepaint(_) => false;
}

/// 버튼(anchor) 아래에 말풍선으로 뜨는 팝오버. 빈 곳을 누르면 닫힙니다.
void showBubble(BuildContext anchor, Widget Function(BuildContext) builder, {double width = 210}) {
  final box = anchor.findRenderObject() as RenderBox;
  final pos = box.localToGlobal(Offset.zero);
  final size = box.size;
  final screenW = MediaQuery.of(anchor).size.width;
  var left = pos.dx + size.width - width + 6;
  if (left < 12) left = 12;
  if (left > screenW - width - 12) left = screenW - width - 12;
  var tailX = pos.dx + size.width / 2 - left - 9;
  if (tailX < 16) tailX = 16;
  if (tailX > width - 34) tailX = width - 34;
  showGeneralDialog(
    context: anchor,
    barrierDismissible: true,
    barrierLabel: 'close',
    barrierColor: Colors.transparent,
    transitionDuration: const Duration(milliseconds: 160),
    transitionBuilder: (c, a, _, child) => FadeTransition(
        opacity: a,
        child: ScaleTransition(
            alignment: Alignment((tailX + 9) / width * 2 - 1, -1),
            scale: Tween(begin: 0.9, end: 1.0).animate(CurvedAnimation(parent: a, curve: Curves.easeOut)),
            child: child)),
    pageBuilder: (c, _, __) => Stack(children: [
      Positioned(
        left: left,
        top: pos.dy + size.height + 2,
        width: width,
        child: Material(
          color: Colors.transparent,
          child: Stack(clipBehavior: Clip.none, children: [
            Padding(
              padding: const EdgeInsets.only(top: 10),
              child: Container(
                width: double.infinity,
                padding: const EdgeInsets.symmetric(vertical: 8),
                decoration: BoxDecoration(
                    color: const Color(0xFFFFFDF0),
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: const Color(0xFFD5C1EF), width: 1.3),
                    boxShadow: [BoxShadow(color: const Color(0xFF493664).withOpacity(0.18), blurRadius: 26, offset: const Offset(0, 10))]),
                child: builder(c),
              ),
            ),
            Positioned(top: 0, left: tailX, child: const CustomPaint(size: Size(18, 11), painter: _UpTail())),
          ]),
        ),
      ),
    ]),
  );
}

Widget bubbleItem(BuildContext c, String label, VoidCallback onTap, {bool danger = false}) => InkWell(
      onTap: () {
        Navigator.pop(c);
        onTap();
      },
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 13),
        child: Align(
            alignment: Alignment.centerLeft,
            child: Text(label, style: noto(13, w: FontWeight.w700, color: danger ? C.red : const Color(0xFF443457)))),
      ),
    );

/// anchor = 알림 버튼의 context
void showNoNotice(BuildContext anchor) => showBubble(
    anchor,
    (c) => Padding(
        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Text('알림', style: noto(13, w: FontWeight.w700, color: const Color(0xFF443457))),
          const SizedBox(height: 6),
          Text('알림 없음', style: noto(12, color: C.muted)),
        ])),
    width: 170);

void showProfileBubble(BuildContext anchor, AppState s, Future<void> Function() change) => showBubble(anchor, (c) => Column(mainAxisSize: MainAxisSize.min, children: [
      bubbleItem(c, '프로필 사진 변경', () async {
        await change();
      }),
      Divider(height: 1, color: const Color(0xFFE9E1F3).withOpacity(0.9), indent: 14, endIndent: 14),
      bubbleItem(c, '설정', () => s.go('settings')),
    ]), width: 190);

Widget _row(Friend f, String name, Widget trailing) => Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Row(children: [
        Avatar(name, color: f.color, photoUrl: f.photoUrl, size: 38),
        const SizedBox(width: 10),
        Expanded(child: Text(name, style: noto(13, w: FontWeight.w700))),
        trailing,
      ]),
    );

void showMembers(BuildContext c, AppState s, GroupSummary g) {
  final ms = s.membersOf(g.id);
  episoDialog(c,
      title: '${g.name} 멤버',
      content: SingleChildScrollView(
        child: Column(children: [
          Row(children: [
            Avatar(s.displayName, image: s.profilePhoto, size: 38),
            const SizedBox(width: 10),
            Expanded(child: Text('${s.displayName} (나)', style: noto(13, w: FontWeight.w700))),
          ]),
          const SizedBox(height: 8),
          for (final id in ms) _row(s.friendById(id), s.nick(s.friendById(id)), const SizedBox()),
        ]),
      ),
      actions: [dlgBtn(c, '닫기', () => Navigator.pop(c), primary: false)]);
}

void showAddMember(BuildContext c, AppState s, GroupSummary g) {
  final cand = s.visibleFriends.where((f) => !s.membersOf(g.id).contains(f.id)).toList();
  episoDialog(c,
      title: '모임에 친구 추가',
      body: cand.isEmpty ? '추가할 수 있는 친구가 없어요.' : null,
      content: cand.isEmpty
          ? null
          : SingleChildScrollView(
              child: Column(children: [
              for (final f in cand)
                _row(f, s.nick(f), Tap(
                    onTap: () {
                      Navigator.pop(c);
                      if (s.online) {
                        s.serverDo(() => SocialApi.inviteMembers(g.id, [f.id]), ok: '${s.nick(f)}님에게 초대장을 보냈어요');
                        return;
                      }
                      s.update(() => s.extraMembers.putIfAbsent(g.id, () => []).add(f.id));
                      s.showToast('${s.nick(f)}님을 모임에 추가했어요');
                    },
                    child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                        decoration: BoxDecoration(color: const Color(0xFFEEE5FF), borderRadius: BorderRadius.circular(12)),
                        child: Text('추가', style: noto(11, w: FontWeight.w700, color: C.purpleDark))))),
            ])),
      actions: [dlgBtn(c, '닫기', () => Navigator.pop(c), primary: false)]);
}

void showFriendMenu(BuildContext c, AppState s, Friend f) {
  Widget item(String t, VoidCallback fn, {bool red = false}) => Tap(
      onTap: () {
        Navigator.pop(c);
        fn();
      },
      child: Container(
          height: 50,
          alignment: Alignment.centerLeft,
          decoration: const BoxDecoration(border: Border(bottom: BorderSide(color: C.line))),
          child: Text(t, style: noto(14, w: FontWeight.w700, color: red ? C.red : C.ink))));
  episoDialog(c,
      tail: false,
      title: s.nick(f),
      content: Column(mainAxisSize: MainAxisSize.min, children: [
        item('프로필 보기', () => _profile(c, s, f)),
        item('별명 수정', () => _nick(c, s, f)),
        item('같이 들어있는 모임 보기', () => _groups(c, s, f)),
        item('삭제', () => _del(c, s, f), red: true),
      ]),
      actions: [dlgBtn(c, '닫기', () => Navigator.pop(c), primary: false)]);
}

void _profile(BuildContext c, AppState s, Friend f) => episoDialog(c,
    tail: false,
    title: '프로필',
    content: Column(mainAxisSize: MainAxisSize.min, children: [
      Avatar(f.name, color: f.color, photoUrl: f.photoUrl, size: 72),
      const SizedBox(height: 12),
      Text(f.name, style: noto(16, w: FontWeight.w700)),
      Text(f.handle, style: noto(12, color: C.muted)),
      if (s.nicknames[f.id] != null) Text('별명 · ${s.nicknames[f.id]}', style: noto(12, color: C.purpleDark)),
    ]),
    actions: [dlgBtn(c, '닫기', () => Navigator.pop(c), primary: false)]);

void _nick(BuildContext c, AppState s, Friend f) {
  final ctl = TextEditingController(text: s.nicknames[f.id] ?? '');
  episoDialog(c,
      tail: false,
      title: '별명 수정',
      content: TextField(
          controller: ctl,
          maxLength: 12,
          autofocus: true,
          style: noto(14),
          decoration: InputDecoration(
              hintText: f.name,
              filled: true,
              fillColor: Colors.white,
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: Color(0xFFDED2EE))))),
      actions: [
        dlgBtn(c, '저장', () async {
          final v = ctl.text.trim();
          Navigator.pop(c);
          if (s.online) {
            await s.serverDo(() => SocialApi.setNickname(f.id, v), ok: '별명을 저장했어요');
            return;
          }
          s.update(() => v.isEmpty ? s.nicknames.remove(f.id) : s.nicknames[f.id] = v);
          s.showToast('별명을 저장했어요');
        }),
        dlgBtn(c, '취소', () => Navigator.pop(c), primary: false),
      ]);
}

void _groups(BuildContext c, AppState s, Friend f) {
  final gs = s.homeGroups.where((g) => s.membersOf(g.id).contains(f.id)).toList();
  episoDialog(c,
      tail: false,
      title: '같이 들어있는 모임',
      body: gs.isEmpty ? '함께하는 모임이 없어요.' : null,
      content: gs.isEmpty
          ? null
          : SingleChildScrollView(
              child: Column(children: [
              for (final g in gs)
                Tap(
                    onTap: () {
                      Navigator.pop(c);
                      s.selectedGroupId = g.id;
                      s.groupReturnScreen = 'friends';
                      s.go('group');
                    },
                    child: Container(
                        height: 50,
                        margin: const EdgeInsets.only(bottom: 8),
                        padding: const EdgeInsets.symmetric(horizontal: 14),
                        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(14), border: Border.all(color: C.line)),
                        child: Row(children: [
                          Expanded(child: Text(g.name, style: noto(13, w: FontWeight.w700))),
                          const Icon(Icons.chevron_right, size: 18, color: C.muted),
                        ]))),
            ])),
      actions: [dlgBtn(c, '닫기', () => Navigator.pop(c), primary: false)]);
}

void _del(BuildContext c, AppState s, Friend f) => episoDialog(c,
    tail: false,
    title: '친구를 삭제할까요?',
    body: '${s.nick(f)}님이 내 친구 목록에서 사라져요.',
    actions: [
      dlgBtn(c, '삭제', () async {
        if (s.online) {
          Navigator.pop(c);
          await s.serverDo(() => SocialApi.removeFriend(f.id), ok: '친구를 삭제했어요');
          return;
        }
        s.update(() {
          s.removedFriends.add(f.id);
          if (f.id == 'yuna') s.requestState = 'none';
          if (f.id == 'seojun') s.acceptedIncoming = false;
        });
        Navigator.pop(c);
        s.showToast('친구를 삭제했어요');
      }, danger: true),
      dlgBtn(c, '취소', () => Navigator.pop(c), primary: false),
    ]);

/// 새 모임: 같은 멤버 구성의 모임이 있으면 알림
void showDuplicateGroup(BuildContext c, AppState s, GroupSummary g) => episoDialog(c,
    title: '같은 멤버의 모임이 있어요',
    body: '선택한 멤버와 똑같은 구성의 \'${g.name}\' 모임이 이미 있어요.',
    actions: [
      dlgBtn(c, '그 모임으로 이동', () {
        Navigator.pop(c);
        s.selectedGroupId = g.id;
        s.groupReturnScreen = 'home';
        s.go('group');
      }),
      dlgBtn(c, '취소', () => Navigator.pop(c), primary: false),
    ]);

/// 선택 동의 항목(camera / photo / notification)이 꺼져 있으면 동의 팝업을 띄운다.
Future<bool> ensureConsent(BuildContext c, AppState s, String key) async {
  if (s.optIn.contains(key)) return true;
  const label = {'camera': '카메라', 'photo': '사진', 'notification': '알림'};
  const why = {
    'camera': 'QR 코드로 모임에 참여할 때 카메라를 사용해요.',
    'photo': '프로필 사진을 고를 때 사진을 사용해요.',
    'notification': '모임 초대와 친구 요청을 알림으로 알려드려요.',
  };
  var ok = false;
  await episoDialog(c,
      tail: false,
      title: '${label[key]} 사용에 동의할까요?',
      body: '${why[key]}\n동의하지 않으면 이 기능을 사용할 수 없어요.',
      actions: [
        dlgBtn(c, '동의하고 계속', () {
          ok = true;
          Navigator.pop(c);
        }),
        dlgBtn(c, '취소', () => Navigator.pop(c), primary: false),
      ]);
  if (ok) s.update(() => s.optIn.add(key));
  return ok;
}
