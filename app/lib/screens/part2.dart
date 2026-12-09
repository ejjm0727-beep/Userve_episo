import 'package:flutter/material.dart';
import '../icons.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets.dart';
import '../dialogs.dart';
import 'part1.dart';
import 'part7.dart';

class SelRow extends StatelessWidget {
  final String name, sub;
  final Color color;
  final ImageProvider? image;
  final String? photoUrl;
  final bool selected;
  final VoidCallback? onTap;
  const SelRow(this.name, this.sub, this.color, this.selected,
      {super.key, this.image, this.photoUrl, this.onTap});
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
            Avatar(name, color: color, image: image, photoUrl: photoUrl),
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
            SelRow(s.nick(f), f.handle, f.color, s.groupFriends.contains(f.id), photoUrl: f.photoUrl, onTap: () {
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
Widget _badge(Widget child, Color bg, Color fg) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 5),
    decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(9)),
    child: DefaultTextStyle(style: noto(9, w: FontWeight.w700, color: fg), child: child));

class GroupScreen extends StatefulWidget {
  const GroupScreen({super.key});
  @override
  State<GroupScreen> createState() => _GroupRoomState();
}

class _GroupRoomState extends State<GroupScreen> {
  final ctrl = TextEditingController();

  @override
  void dispose() {
    ctrl.dispose();
    super.dispose();
  }

  void _send(AppState s) {
    final t = ctrl.text.trim();
    if (t.isEmpty) return;
    ctrl.clear();
    s.update(() => s.groupMessages.putIfAbsent(s.activeGroup.id, () => []).add(t));
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final g = s.activeGroup;
    final top = topInset(context);
    const vi = Color(0xFF7253A6);
    final messages = s.groupMessages[g.id] ?? const <String>[];
    return Container(
      decoration: const BoxDecoration(
          gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [Color(0xFFA9C2FF), Color(0xFFB5CAFF), Color(0xFFE9E6FF)],
              stops: [0, 0.45, 1])),
      child: LayoutBuilder(builder: (context, box) {
        final k = box.maxWidth / 402; // 시안 가로 폭 기준 배율
        return Stack(children: [
          Positioned(
              left: 0,
              right: 0,
              bottom: 0,
              child: Image.asset(asset('group-scenery.png'), fit: BoxFit.fitWidth)),
          // 녹음 기록 / 웹툰 기록 카드
          Positioned(
            left: 0,
            right: 0,
            top: top + 58,
            height: 170 * k,
            child: Stack(children: [
              Positioned.fill(child: Image.asset(asset('group-cards.png'), fit: BoxFit.fill)),
              Positioned(
                  left: 19 * k,
                  top: 24 * k,
                  width: 175 * k,
                  height: 120 * k,
                  child: GestureDetector(behavior: HitTestBehavior.opaque, onTap: () {
                    if (g.hasActivity) {
                      s.go('review');
                    } else {
                      s.showToast('아직 녹음 기록이 없어요');
                    }
                  })),
              Positioned(
                  left: 210 * k,
                  top: 24 * k,
                  width: 175 * k,
                  height: 120 * k,
                  child: GestureDetector(behavior: HitTestBehavior.opaque, onTap: () => s.openArchiveBook(g.id))),
            ]),
          ),
          if (messages.isNotEmpty)
            Positioned(
              left: 18,
              right: 18,
              top: top + 58 + 160 * k,
              bottom: 86,
              child: ListView(reverse: true, padding: EdgeInsets.zero, children: [
                for (final m in messages.reversed)
                  Align(
                    alignment: Alignment.centerRight,
                    child: Container(
                      constraints: const BoxConstraints(maxWidth: 260),
                      margin: const EdgeInsets.only(top: 8),
                      padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 11),
                      decoration: BoxDecoration(
                          color: Colors.white.withOpacity(0.94),
                          borderRadius: const BorderRadius.only(
                              topLeft: Radius.circular(18),
                              topRight: Radius.circular(6),
                              bottomLeft: Radius.circular(18),
                              bottomRight: Radius.circular(18))),
                      child: Text(m, style: noto(12, color: const Color(0xFF4D4258), height: 1.5)),
                    ),
                  ),
              ]),
            ),
          Positioned(
            left: 0,
            right: 0,
            top: 0,
            child: Padding(
              padding: EdgeInsets.fromLTRB(12, top, 10, 0),
              child: SizedBox(
                height: 68,
                child: Row(children: [
                  IconBtn('back', size: 42, color: vi, onTap: () => s.groupReturnScreen == 'friends'
                      ? s.navBack(() => s.go('friends')) // 친구 → 모임으로 온 경우: 기록을 되감아 두 화면에 갇히지 않게
                      : s.go(s.groupReturnScreen)),
                  const SizedBox(width: 4),
                  Expanded(
                      child: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(g.name,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: noto(16, w: FontWeight.w800, color: const Color(0xFF3E3152), height: 1.35)),
                    Text('멤버 ${g.members + (s.extraMembers[g.id]?.length ?? 0)}명', style: noto(10, color: const Color(0xFF6B607C))),
                  ])),
                  IconBtn('users', size: 40, color: const Color(0xFF3E3152), onTap: () => showMemberSheet(context, s, g)),
                  IconBtn('more', size: 40, color: const Color(0xFF3E3152), onTap: () => s.showToast('모임 설정은 준비 중이에요')),
                ]),
              ),
            ),
          ),
          // 하단 입력줄: 마이크 = 새 대화 녹음
          Positioned(
            left: 20,
            right: 20,
            bottom: 24,
            child: Row(children: [
              Tap(
                onTap: () => s.go('participants'),
                child: Container(
                    width: 48,
                    height: 48,
                    decoration: BoxDecoration(color: Colors.white, shape: BoxShape.circle, boxShadow: _barShadow),
                    child: const Center(child: Ico('mic', size: 25, color: Color(0xFF9875D4)))),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Container(
                  height: 50,
                  alignment: Alignment.center,
                  padding: const EdgeInsets.symmetric(horizontal: 18),
                  decoration: BoxDecoration(color: Colors.white.withOpacity(0.86), borderRadius: BorderRadius.circular(999), boxShadow: _barShadow),
                  child: TextField(
                    controller: ctrl,
                    onSubmitted: (_) => _send(s),
                    style: noto(13),
                    decoration: InputDecoration(
                        border: InputBorder.none, isCollapsed: true, hintText: '메시지를 입력하세요', hintStyle: noto(13, color: const Color(0xFFA49DAD))),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Tap(
                onTap: () => _send(s),
                child: Container(
                    width: 50,
                    height: 50,
                    decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        gradient: const LinearGradient(
                            begin: Alignment(-0.7, -1), end: Alignment(0.7, 1), colors: [Color(0xFFB396E3), Color(0xFF9875D4)]),
                        boxShadow: _barShadow),
                    child: const Center(child: Ico('send', size: 23, color: Colors.white))),
              ),
            ]),
          ),
        ]);
      }),
    );
  }
}

final _barShadow = [BoxShadow(color: const Color(0xFF4F3D7A).withOpacity(0.16), blurRadius: 18, offset: const Offset(0, 8))];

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
          for (final f in (s.online ? s.joinedOf(s.selectedGroupId).map(s.friendById).toList() : s.visibleFriends))
            SelRow(s.nick(f), s.participants.contains(f.id) ? '이번 대화에 참여' : '참여하지 않음', f.color,
                s.participants.contains(f.id), photoUrl: f.photoUrl,
                onTap: () => s.toggleIn(s.participants, f.id)),
          const SizedBox(height: 14),
          Btn('${s.participants.length + 1}명 선택 완료',
              onTap: s.participants.isEmpty
                  ? null
                  : () {
                      s.consents = ['me'];
                      s.assignments = {};
                      s.go('duration');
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
    final ps = s.participants.map((id) => s.friendById(id)).toList();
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
      Header('녹음 시간', onBack: () => s.go('participants')),
      Expanded(
        child: Scroll(top: 20, bottom: 38, [
          const StepBar(2, 2),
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
            child: Row(children: [opt(300, '짧고 선명한 순간'), const SizedBox(width: 13), opt(600, '여유로운 긴 이야기')]),
          ),
          Btn('${s.durationLimit ~/ 60}분 녹음 준비하기', onTap: () async {
            if (!await s.createRecordingSession() || !await s.setRecordingDuration()) return;
            s.seconds = 0;
            s.recordState = 'ready';
            s.go('recording');
          }),
        ]),
      ),
    ]);
  }
}
