import 'package:flutter/material.dart';
import '../data.dart';
import '../icons.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets.dart';
import '../dialogs.dart';
import 'part1.dart';

class SelRow extends StatelessWidget {
  final String name, sub;
  final Color color;
  final ImageProvider? image;
  final bool selected;
  final VoidCallback? onTap;
  const SelRow(this.name, this.sub, this.color, this.selected,
      {super.key, this.image, this.onTap});
  @override
  Widget build(BuildContext context) => Tap(
        onTap: onTap,
        child: Container(
          constraints: const BoxConstraints(minHeight: 72),
          margin: const EdgeInsets.only(bottom: 10),
          padding: const EdgeInsets.fromLTRB(13, 10, 13, 10),
          decoration: BoxDecoration(
              color: selected ? const Color(0xFFFAF8FF) : Colors.white.withOpacity(0.8),
              borderRadius: BorderRadius.circular(21),
              border: Border.all(color: selected ? const Color(0xFFBCA9DA) : const Color(0xFFE0D5EF)),
              boxShadow: [
                BoxShadow(
                    color: const Color(0xFF533E71).withOpacity(0.06),
                    blurRadius: 20,
                    offset: const Offset(0, 8))
              ]),
          child: Row(children: [
            Avatar(name, color: color, image: image),
            const SizedBox(width: 12),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(name, style: noto(14, w: FontWeight.w700)),
              Text(sub, style: noto(10, color: C.muted)),
            ])),
            CheckControl(selected),
          ]),
        ),
      );
}

Widget demoNote(String bold, String text, String btn, VoidCallback onTap) => SpeechCard(
      bg: const Color(0xFFFAF7FF),
      border: const Color(0xFFCDB7F5),
      radius: 14,
      tailRight: 30,
      padding: const EdgeInsets.fromLTRB(13, 12, 13, 12),
      child: Row(children: [
        const Ico('spark', size: 17, color: C.purpleDark),
        const SizedBox(width: 9),
        Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(bold, style: noto(10, w: FontWeight.w700, color: C.purpleDark)),
          Text(text, style: noto(10, color: C.muted)),
        ])),
        const SizedBox(width: 9),
        Tap(
          onTap: onTap,
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 7),
            decoration: BoxDecoration(color: C.purple, borderRadius: BorderRadius.circular(9)),
            child: Text(btn, style: noto(10, w: FontWeight.w700, color: Colors.white)),
          ),
        ),
      ]),
    );

Widget helper(String t) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 11),
    child: Text(t, textAlign: TextAlign.center, style: noto(10, color: C.muted)));

// ───────── createGroup
class CreateGroupScreen extends StatelessWidget {
  const CreateGroupScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    return Column(children: [
      Header('새 모임 만들기', onBack: () => s.go(s.createGroupReturnScreen)),
      Expanded(
        child: Scroll(top: 20, bottom: 38, [
          const StepBar(1, 2),
          introCopy('새로운 이야기책', '어떤 모임인가요?', '모임은 앞으로의 에피소드가 차곡차곡 담길 한 권의 책이 돼요.', compact: true),
          _GroupName(),
          Padding(
            padding: const EdgeInsets.fromLTRB(3, 10, 3, 12),
            child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
              Text('친구 초대', style: noto(14, w: FontWeight.w700)),
              Text('친구만 초대할 수 있어요', style: noto(10, color: C.muted)),
            ]),
          ),
          for (final f in s.visibleFriends)
            SelRow(s.nick(f), f.handle, f.color, s.groupFriends.contains(f.id), onTap: () {
              s.toggleIn(s.groupFriends, f.id);
              final d = s.duplicateGroup();
              if (d != null) showDuplicateGroup(context, s, d);
            }),
          const SizedBox(height: 14),
          Btn('모임 만들고 초대 보내기',
              onTap: s.groupName.trim().isEmpty || s.groupFriends.isEmpty
                  ? null
                  : () {
                      s.groupMade = true;
                      s.showToast('초대장을 보냈어요');
                      s.go(s.createGroupReturnScreen);
                    }),
          helper('친구가 초대를 수락하면 모임에 참여해요.'),
        ]),
      ),
    ]);
  }
}

class _GroupName extends StatefulWidget {
  @override
  State<_GroupName> createState() => _GroupNameState();
}

class _GroupNameState extends State<_GroupName> {
  late final c = TextEditingController(text: AppScope.of(context).groupName);
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      FieldLabel('모임 이름',
          controller: c, hint: '예: 금요일 저녁 클럽', maxLength: 16, onChanged: (v) => s.update(() => s.groupName = v)),
    ]);
  }
}

// ───────── group room
Widget _kindIcon(String ic) => Container(
    width: 42,
    height: 42,
    decoration: BoxDecoration(color: const Color(0xFFEEE5FF), borderRadius: BorderRadius.circular(15)),
    child: Center(child: Ico(ic, size: 20, color: const Color(0xFF7253A6))));

Widget _badge(Widget child, Color bg, Color fg) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 5),
    decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(9)),
    child: DefaultTextStyle(style: noto(9, w: FontWeight.w700, color: fg), child: child));

Widget _sys(String t, String time) => Padding(
    padding: const EdgeInsets.only(top: 19, bottom: 11),
    child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
      Container(
          padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
          decoration: BoxDecoration(color: const Color(0xFFEEE8F6), borderRadius: BorderRadius.circular(999)),
          child: Text(t, style: noto(9, color: const Color(0xFF8A8192)))),
      const SizedBox(width: 7),
      Text(time, style: noto(9, color: const Color(0xFFAAA2B0))),
    ]));

BoxDecoration _actCard() => BoxDecoration(
    color: Colors.white,
    borderRadius: BorderRadius.circular(23),
    border: Border.all(color: const Color(0xFFE5DAF7)),
    boxShadow: [BoxShadow(color: const Color(0xFF5B447E).withOpacity(0.09), blurRadius: 25, offset: const Offset(0, 10))]);

class GroupScreen extends StatelessWidget {
  const GroupScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final g = s.activeGroup;
    final top = topInset(context);
    const vi = Color(0xFF7253A6);
    return Container(
      color: const Color(0xFFF7F4FF),
      child: Stack(children: [
        Column(children: [
          Container(
            height: top + 68,
            padding: EdgeInsets.fromLTRB(10, top, 10, 0),
            decoration: BoxDecoration(
                color: const Color(0xFFF7F4FF).withOpacity(0.96),
                border: Border(bottom: BorderSide(color: const Color(0xFFD3C3EE).withOpacity(0.65)))),
            child: Row(children: [
              IconBtn('back', size: 42, color: C.ink, onTap: () => s.go(s.groupReturnScreen)),
              Expanded(
                  child: Padding(
                padding: const EdgeInsets.only(left: 4),
                child: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(g.name,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: noto(15, w: FontWeight.w800, color: const Color(0xFF3E3152), height: 1.35)),
                  Text('멤버 ${g.members + (s.extraMembers[g.id]?.length ?? 0)}명', style: noto(9, color: const Color(0xFF81768E))),
                ]),
              )),
              IconBtn('plus', size: 38, color: vi, onTap: () => showAddMember(context, s, g)),
              IconBtn('users', size: 38, color: vi, onTap: () => showMembers(context, s, g)),
              IconBtn('more', size: 38, color: vi, onTap: () => s.showToast('모임 설정은 준비 중이에요')),
            ]),
          ),
          Expanded(
            child: Container(
              decoration: const BoxDecoration(
                  gradient: LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      colors: [Color(0xFFF7F4FF), Color(0xFFF5F1FC)])),
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(18, 17, 18, 148),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Padding(
                    padding: const EdgeInsets.only(top: 3, bottom: 18),
                    child: Row(children: [
                      const Expanded(child: Divider(color: Color(0xFFE4DCF0), height: 1)),
                      Container(
                          margin: const EdgeInsets.symmetric(horizontal: 10),
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                          decoration: BoxDecoration(color: Colors.white.withOpacity(0.72), borderRadius: BorderRadius.circular(999)),
                          child: Text('오늘', style: noto(9, w: FontWeight.w700, color: const Color(0xFF948A9E)))),
                      const Expanded(child: Divider(color: Color(0xFFE4DCF0), height: 1)),
                    ]),
                  ),
                  Padding(
                    padding: const EdgeInsets.only(right: 20, bottom: 25),
                    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Container(
                          width: 34,
                          height: 34,
                          decoration: const BoxDecoration(color: Color(0xFFFFF2A8), shape: BoxShape.circle),
                          child: const Center(child: Ico('spark', size: 18, color: vi))),
                      const SizedBox(width: 9),
                      Flexible(
                        child: Container(
                          constraints: const BoxConstraints(maxWidth: 285),
                          padding: const EdgeInsets.fromLTRB(15, 12, 15, 12),
                          decoration: BoxDecoration(
                              color: Colors.white,
                              border: Border.all(color: const Color(0xFFE9E1F3)),
                              borderRadius: const BorderRadius.only(
                                  topLeft: Radius.circular(6),
                                  topRight: Radius.circular(19),
                                  bottomLeft: Radius.circular(19),
                                  bottomRight: Radius.circular(19))),
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text('EPISO', style: noto(10, w: FontWeight.w700, color: vi)),
                            const SizedBox(height: 4),
                            Text('오늘의 이야기를 웹툰으로 만들어 볼까요?',
                                style: noto(12, color: const Color(0xFF4D4258), height: 1.55)),
                          ]),
                        ),
                      ),
                    ]),
                  ),
                  if (s.isCreatedGroup) ...[
                    _sys('모임 초대장을 보냈어요', '방금'),
                    Container(
                      padding: const EdgeInsets.all(16),
                      decoration: _actCard(),
                      child: Row(children: [
                        _kindIcon('send'),
                        const SizedBox(width: 10),
                        Expanded(
                            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text('모임 초대 전송', style: noto(13, w: FontWeight.w700, color: const Color(0xFF443457))),
                          const SizedBox(height: 3),
                          Text('${s.invitedGroupFriendNames}에게 초대장을 보냈어요',
                              style: noto(9, color: const Color(0xFF8B8294))),
                        ])),
                        const SizedBox(width: 10),
                        s.groupAccepted
                            ? _badge(const Text('수락 완료'), const Color(0xFFEDF8F2), const Color(0xFF4B9A7C))
                            : _badge(const Text('수락 대기'), const Color(0xFFFFF6D8), const Color(0xFF98752D)),
                      ]),
                    ),
                    if (!s.groupAccepted)
                      Container(
                        margin: const EdgeInsets.only(top: 10),
                        padding: const EdgeInsets.fromLTRB(14, 12, 12, 12),
                        decoration: BoxDecoration(
                            color: const Color(0xFFFFFDF0),
                            borderRadius: BorderRadius.circular(16),
                            border: Border.all(color: const Color(0xFFE9E1F3))),
                        child: Row(children: [
                          const Ico('spark', size: 17, color: Color(0xFF8C4FD0)),
                          const SizedBox(width: 8),
                          Expanded(
                              child: Text('프로토타입 데모 · 상대방의 수락을 시뮬레이션할 수 있어요.',
                                  style: noto(10, color: const Color(0xFF6B5A86), height: 1.5))),
                          const SizedBox(width: 8),
                          Tap(
                              onTap: () {
                                s.update(() => s.groupAccepted = true);
                                s.showToast('친구가 모임에 참여했어요');
                              },
                              child: Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                                  decoration: BoxDecoration(color: const Color(0xFFFFF2A8), borderRadius: BorderRadius.circular(999)),
                                  child: Text('수락 받기', style: noto(11, w: FontWeight.w700, color: const Color(0xFF65552A))))),
                        ]),
                      ),
                  ],
                  if (g.hasActivity) ...[
                    _sys('녹음이 완료되었어요', '오후 8:12'),
                    Container(
                      padding: const EdgeInsets.all(16),
                      decoration: _actCard(),
                      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                        Row(children: [
                          _kindIcon('mic'),
                          const SizedBox(width: 10),
                          Expanded(
                              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text('대화 녹음 완료', style: noto(13, w: FontWeight.w700, color: const Color(0xFF443457))),
                            const SizedBox(height: 3),
                            Text('오늘 · ${fmt(s.seconds > 72 ? s.seconds : 72)}',
                                style: noto(9, color: const Color(0xFF8B8294))),
                          ])),
                          _badge(
                              Row(mainAxisSize: MainAxisSize.min, children: const [
                                Ico('check', size: 13, color: Color(0xFF4B9A7C)),
                                SizedBox(width: 3),
                                Text('완료')
                              ]),
                              const Color(0xFFEDF8F2),
                              const Color(0xFF4B9A7C)),
                        ]),
                        Container(
                          margin: const EdgeInsets.fromLTRB(0, 14, 0, 12),
                          padding: const EdgeInsets.fromLTRB(12, 11, 12, 11),
                          decoration: BoxDecoration(color: const Color(0xFFFAF8FD), borderRadius: BorderRadius.circular(13)),
                          child: Row(children: [
                            const Ico('users', size: 15, color: Color(0xFF716777)),
                            const SizedBox(width: 5),
                            Text('참여 ${s.participants.length + 1}명', style: noto(9, color: const Color(0xFF716777))),
                            const SizedBox(width: 14),
                            const Ico('clock', size: 15, color: Color(0xFF716777)),
                            const SizedBox(width: 5),
                            Text('오후 8:12', style: noto(9, color: const Color(0xFF716777))),
                          ]),
                        ),
                        Tap(
                          onTap: () => s.go('review'),
                          child: Container(
                            height: 40,
                            alignment: Alignment.center,
                            decoration: BoxDecoration(color: const Color(0xFFEEE5FF), borderRadius: BorderRadius.circular(12)),
                            child: Text('녹음 확인하기', style: noto(10, w: FontWeight.w800, color: const Color(0xFF60438F))),
                          ),
                        ),
                      ]),
                    ),
                    _sys('웹툰 생성과 에피소드 저장이 완료되었어요', '오후 8:18'),
                    Container(
                      padding: const EdgeInsets.all(14),
                      decoration: _actCard(),
                      child: Row(children: [
                        Transform.rotate(
                          angle: -0.0349,
                          child: Container(
                            width: 82,
                            height: 104,
                            padding: const EdgeInsets.all(5),
                            decoration: BoxDecoration(
                                color: Colors.white,
                                borderRadius: BorderRadius.circular(13),
                                border: Border.all(color: const Color(0xFF5B486D), width: 2)),
                            child: GridView.count(
                                physics: const NeverScrollableScrollPhysics(),
                                crossAxisCount: 2,
                                mainAxisSpacing: 4,
                                crossAxisSpacing: 4,
                                padding: EdgeInsets.zero,
                                children: List.generate(
                                    4,
                                    (i) => Container(
                                        decoration: BoxDecoration(
                                            borderRadius: BorderRadius.circular(4),
                                            gradient: LinearGradient(
                                                begin: const Alignment(-0.7, -1),
                                                end: const Alignment(0.7, 1),
                                                colors: i == 1 || i == 2
                                                    ? const [Color(0xFFEEE5FF), Color(0xFFDFF4ED)]
                                                    : const [Color(0xFFD9E6FF), Color(0xFFFFF4B5)]))))),
                          ),
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text('${s.savedNew ? "4화" : "3화"} · 오늘', style: noto(9, w: FontWeight.w800, color: vi)),
                          const SizedBox(height: 5),
                          Text(s.savedNew ? '비 오는 날의 우산 작전' : '우산 하나, 마음은 셋',
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: noto(13, w: FontWeight.w700, color: const Color(0xFF443457), height: 1.4)),
                          const SizedBox(height: 3),
                          Text(comicStyles[s.selectedStyle].name, style: noto(9, color: const Color(0xFF8B8294))),
                          const SizedBox(height: 10),
                          Tap(
                            onTap: () => s.go('reader'),
                            child: Container(
                              height: 31,
                              padding: const EdgeInsets.symmetric(horizontal: 10),
                              decoration: BoxDecoration(color: const Color(0xFFFFF2A8), borderRadius: BorderRadius.circular(12)),
                              child: Row(mainAxisSize: MainAxisSize.min, children: [
                                Text('웹툰 보기', style: noto(10, w: FontWeight.w800, color: const Color(0xFF60438F))),
                                const SizedBox(width: 3),
                                const Ico('chevron', size: 15, color: Color(0xFF60438F)),
                              ]),
                            ),
                          ),
                        ])),
                      ]),
                    ),
                  ] else if (!s.isCreatedGroup)
                    Container(
                      margin: const EdgeInsets.only(top: 40),
                      padding: const EdgeInsets.fromLTRB(24, 33, 24, 33),
                      decoration: BoxDecoration(
                          color: Colors.white.withOpacity(0.62),
                          borderRadius: BorderRadius.circular(24),
                          border: Border.all(color: const Color(0xFFD5C5EC))),
                      child: Column(children: [
                        Container(
                            width: 54,
                            height: 54,
                            margin: const EdgeInsets.only(bottom: 13),
                            decoration: BoxDecoration(color: const Color(0xFFEEE5FF), borderRadius: BorderRadius.circular(20)),
                            child: const Center(child: Ico('clock', size: 25, color: vi))),
                        Text('아직 활동 기록이 없어요', style: noto(13, w: FontWeight.w700, color: const Color(0xFF4A3C59))),
                        const SizedBox(height: 7),
                        Text('첫 대화를 기록하면 녹음과 웹툰 활동이 이곳에 차곡차곡 쌓여요.',
                            textAlign: TextAlign.center,
                            style: noto(10, color: const Color(0xFF8A8192), height: 1.6)),
                      ]),
                    ),
                ]),
              ),
            ),
          ),
        ]),
        Positioned(
          left: 18,
          right: 18,
          bottom: 18,
          child: Tap(
            onTap: () => s.go('participants'),
            child: Container(
              height: 54,
              decoration: BoxDecoration(
                  gradient: const LinearGradient(
                      begin: Alignment(-0.7, -1), end: Alignment(0.7, 1), colors: [Color(0xFFB396E3), Color(0xFF9875D4)]),
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(color: const Color(0xFFEFE6FF).withOpacity(0.86)),
                  boxShadow: [
                    BoxShadow(color: const Color(0xFFA981E2).withOpacity(0.42), blurRadius: 20),
                    BoxShadow(color: const Color(0xFF664995).withOpacity(0.22), blurRadius: 26, offset: const Offset(0, 12))
                  ]),
              child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                const Ico('mic', size: 21, color: Colors.white),
                const SizedBox(width: 8),
                Text('새로운 대화 기록하기', style: noto(14, w: FontWeight.w800, color: Colors.white)),
              ]),
            ),
          ),
        ),
      ]),
    );
  }
}

// ───────── participants
class ParticipantsScreen extends StatelessWidget {
  const ParticipantsScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    return Column(children: [
      Header('참여자 선택', onBack: () => s.go('group')),
      Expanded(
        child: Scroll(top: 20, bottom: 38, [
          const StepBar(1, 3),
          introCopy('이번 대화에는', '누가 함께하나요?', '모임 전체 멤버 중 지금 이 자리에 있는 사람만 선택해 주세요.', compact: true),
          SelRow(s.displayName, '녹음 진행자 · 나', const Color(0xFFDDCCFA), true, image: s.profilePhoto),
          for (final f in s.visibleFriends)
            SelRow(s.nick(f), s.participants.contains(f.id) ? '이번 대화에 참여' : '참여하지 않음', f.color,
                s.participants.contains(f.id),
                onTap: () => s.toggleIn(s.participants, f.id)),
          const SizedBox(height: 14),
          Btn('${s.participants.length + 1}명 선택 완료',
              onTap: s.participants.isEmpty
                  ? null
                  : () {
                      s.consents = ['me'];
                      s.assignments = {};
                      s.go('consent');
                    }),
        ]),
      ),
    ]);
  }
}

// ───────── consent
class ConsentScreen extends StatelessWidget {
  const ConsentScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    Widget row(String name, String sub, Color color, bool done, bool last, {ImageProvider? img, bool me = false}) =>
        Container(
          constraints: const BoxConstraints(minHeight: 67),
          decoration: BoxDecoration(
              border: last ? null : const Border(bottom: BorderSide(color: C.line))),
          child: Row(children: [
            Avatar(name, color: color, image: img),
            const SizedBox(width: 11),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(name, style: noto(13, w: FontWeight.w700)),
              Text(sub, style: noto(9, color: C.muted)),
            ])),
            _badge(
                done
                    ? Row(mainAxisSize: MainAxisSize.min, children: const [
                        Ico('check', size: 14, color: C.green),
                        SizedBox(width: 3),
                        Text('동의 완료')
                      ])
                    : const Text('대기 중'),
                done ? const Color(0xFFE9F7F2) : const Color(0xFFF2EFF4),
                done ? C.green : const Color(0xFF8B8490)),
          ]),
        );
    final ps = s.participants.map((id) => allFriends.firstWhere((x) => x.id == id)).toList();
    return Column(children: [
      Header('녹음 동의', onBack: () => s.go('participants')),
      Expanded(
        child: Scroll(top: 20, bottom: 38, [
          const StepBar(2, 3),
          Padding(
            padding: const EdgeInsets.fromLTRB(2, 24, 2, 30),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              eyebrow('서로 안심할 수 있게'),
              Text('모두의 동의를\n기다리고 있어요', style: noto(29, w: FontWeight.w700, height: 1.32, ls: -1.16)),
              const SizedBox(height: 12),
              Text('각자의 기기에서 직접 동의해야 녹음을 시작할 수 있어요.',
                  style: noto(14, color: C.muted, height: 1.65)),
            ]),
          ),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 3),
            decoration: BoxDecoration(
                color: Colors.white.withOpacity(0.6),
                borderRadius: BorderRadius.circular(18),
                border: Border.all(color: C.line)),
            child: Column(children: [
              row(s.displayName, '나', const Color(0xFFDDCCFA), true, ps.isEmpty, img: s.profilePhoto),
              for (var i = 0; i < ps.length; i++)
                row(ps[i].name, s.consents.contains(ps[i].id) ? '녹음 참여에 동의했어요' : '응답을 기다리는 중', ps[i].color,
                    s.consents.contains(ps[i].id), i == ps.length - 1),
            ]),
          ),
          const SizedBox(height: 48),
          if (!s.fullConsent) ...[
            demoNote('프로토타입 데모', '다른 참여자의 기기 응답을 시뮬레이션해요.', '모두 동의',
                () => s.update(() => s.consents = ['me', ...s.participants])),
            const SizedBox(height: 18),
          ],
          Btn(s.fullConsent ? '모두 동의했어요' : '${s.consents.length}/${s.participants.length + 1}명 동의 대기 중',
              onTap: s.fullConsent ? () => s.go('duration') : null),
          helper('진행자가 다른 사람 대신 동의할 수 없어요.'),
        ]),
      ),
    ]);
  }
}

// ───────── duration
class DurationScreen extends StatelessWidget {
  const DurationScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    Widget opt(int v, String tag) {
      final sel = s.durationLimit == v;
      return Expanded(
        child: Tap(
          onTap: () => s.update(() => s.durationLimit = v),
          child: Container(
            height: 264,
            padding: const EdgeInsets.fromLTRB(10, 24, 10, 18),
            decoration: BoxDecoration(
                gradient: sel
                    ? const LinearGradient(
                        begin: Alignment(-0.6, -1),
                        end: Alignment(0.6, 1),
                        colors: [Color(0xE6FFFFFF), Color(0xE0F2E2FF)])
                    : null,
                color: sel ? null : Colors.white.withOpacity(0.76),
                borderRadius: BorderRadius.circular(27),
                border: Border.all(
                    color: sel ? const Color(0xFFAC70E7) : const Color(0xFFD0BCE9).withOpacity(0.8),
                    width: sel ? 2 : 1.5),
                boxShadow: [
                  BoxShadow(
                      color: (sel ? const Color(0xFF734CA3) : const Color(0xFF513974)).withOpacity(sel ? 0.17 : 0.11),
                      blurRadius: sel ? 32 : 28,
                      offset: Offset(0, sel ? 17 : 15))
                ]),
            child: Stack(clipBehavior: Clip.none, children: [
              Positioned(
                top: -10,
                right: 4,
                child: Container(
                  width: 29,
                  height: 29,
                  decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      gradient: sel
                          ? const LinearGradient(
                              begin: Alignment(-0.7, -1), end: Alignment(0.7, 1), colors: [Color(0xFFC48CF0), Color(0xFF9B61D7)])
                          : null,
                      color: sel ? null : Colors.white.withOpacity(0.38),
                      border: sel ? null : Border.all(color: const Color(0xFFCDB8E3), width: 1.5)),
                  child: sel ? const Center(child: Ico('check', size: 16, color: Colors.white)) : null,
                ),
              ),
              Column(children: [
                Container(
                    width: 52,
                    height: 52,
                    decoration: BoxDecoration(
                        color: sel ? const Color(0xFFEBD8FF) : C.lavender, shape: BoxShape.circle),
                    child: Center(child: Ico('mic', size: 26, color: sel ? const Color(0xFF8C4FD0) : C.purpleDark))),
                const Spacer(),
                Row(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.baseline, textBaseline: TextBaseline.alphabetic, children: [
                  Text('${v ~/ 60}', style: dm(53, w: FontWeight.w700, ls: -3.2)),
                  Text('분', style: noto(15, w: FontWeight.w800)),
                ]),
                const SizedBox(height: 17),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 8),
                  decoration: BoxDecoration(
                      color: const Color(0xFFFFF2A8),
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(color: const Color(0xFFE9CF68).withOpacity(0.58))),
                  child: Text(tag, style: noto(10, w: FontWeight.w700, color: const Color(0xFF65552A))),
                ),
              ]),
            ]),
          ),
        ),
      );
    }

    return Column(children: [
      Header('녹음 시간', onBack: () => s.go('consent')),
      Expanded(
        child: Scroll(top: 20, bottom: 38, [
          const StepBar(3, 3),
          Container(
            constraints: const BoxConstraints(minHeight: 150),
            margin: const EdgeInsets.fromLTRB(0, 24, 0, 18),
            child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
              Transform.scale(
                  scale: 1.18,
                  child: Image.asset(asset('generation-loading/star-character.png'), width: 104, height: 88, fit: BoxFit.contain)),
              const SizedBox(width: 2),
              Flexible(
                child: Container(
                  constraints: const BoxConstraints(maxWidth: 270),
                  padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 25),
                  decoration: BoxDecoration(
                      color: const Color(0xFFFFFDF0).withOpacity(0.96),
                      borderRadius: BorderRadius.circular(27),
                      boxShadow: [BoxShadow(color: const Color(0xFF493664).withOpacity(0.14), blurRadius: 32, offset: const Offset(0, 15))]),
                  child: Text('얼마나 녹음할까요?',
                      textAlign: TextAlign.center,
                      style: noto(22, w: FontWeight.w700, color: const Color(0xFF523377), height: 1.35, ls: -0.88)),
                ),
              ),
            ]),
          ),
          Padding(
            padding: const EdgeInsets.only(top: 4, bottom: 28),
            child: Row(children: [opt(300, '짧고 가볍게'), const SizedBox(width: 13), opt(600, '충분히 길게')]),
          ),
          Btn('녹음 시작하기', onTap: () {
            s.seconds = 0;
            s.recordState = 'ready';
            s.go('recording');
          }),
        ]),
      ),
    ]);
  }
}
