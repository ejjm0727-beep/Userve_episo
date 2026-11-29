import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../data.dart';
import '../icons.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets.dart';
import 'part1.dart';

// ───────── record
class RecordScreen extends StatefulWidget {
  const RecordScreen({super.key});
  @override
  State<RecordScreen> createState() => _RecordState();
}

class _RecordState extends State<RecordScreen> with SingleTickerProviderStateMixin {
  late final AnimationController anim =
      AnimationController(vsync: this, duration: const Duration(seconds: 2))..repeat();
  @override
  void dispose() {
    anim.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final st = s.recordState;
    final ringColor = st == 'recording' ? C.red : st == 'paused' ? const Color(0xFFED8FA8) : C.purple;
    final btnBg = st == 'recording' ? const Color(0xFFFFE9EB) : st == 'paused' ? const Color(0xFFFFF1D9) : const Color(0xF4F4EEFF);
    final inner = st == 'recording' ? C.red : st == 'paused' ? const Color(0xFFE0A53E) : null;
    final icon = st == 'recording' ? 'pause' : st == 'paused' ? 'play' : 'mic';
    final msg = st == 'ready' ? '준비되면 시작해 주세요' : st == 'recording' ? '지금 이 순간을 담고 있어요' : '잠시 멈췄어요';
    final lbl = st == 'ready' ? '눌러서 녹음 시작' : st == 'recording' ? '눌러서 일시 정지' : '눌러서 이어서 녹음';
    return Stack(children: [
      Column(children: [
        Header('대화 녹음',
            onBack: () {
              if (st == 'ready') s.go('duration');
            },
            right: Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 5),
              decoration: BoxDecoration(color: C.lavender, borderRadius: BorderRadius.circular(10)),
              child: Text('${s.participants.length + 1}명', style: noto(10, w: FontWeight.w700, color: C.purpleDark)),
            )),
        Expanded(
          child: Container(
            decoration: const BoxDecoration(
                gradient: RadialGradient(
                    center: Alignment(0, -0.16),
                    radius: 0.6,
                    colors: [Color(0xB8DCCCFC), Color(0x00DCCCFC)]),
                color: Color(0x00000000)),
            child: SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(24, 28, 24, 30),
              child: Column(children: [
                SizedBox(
                  height: 72,
                  child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                    Transform.scale(
                        scale: 1.28,
                        child: Image.asset(asset('generation-loading/star-character.png'),
                            width: 78, height: 62, fit: BoxFit.contain)),
                    const SizedBox(width: 6),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 10),
                      decoration: BoxDecoration(
                          color: const Color(0xEBFFFCE2),
                          borderRadius: BorderRadius.circular(18),
                          boxShadow: [BoxShadow(color: const Color(0xFF6F5831).withOpacity(0.07), blurRadius: 20, offset: const Offset(0, 8))]),
                      child: Text(msg, style: noto(11, w: FontWeight.w700, color: const Color(0xFF645B28))),
                    ),
                  ]),
                ),
                const SizedBox(height: 31),
                Row(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.baseline, textBaseline: TextBaseline.alphabetic, children: [
                  Text(fmt(s.seconds), style: dm(42, w: FontWeight.w700, ls: -1.68)),
                  const SizedBox(width: 6),
                  Text('/ ${fmt(s.durationLimit)}', style: dm(14, w: FontWeight.w600, color: C.muted)),
                ]),
                const SizedBox(height: 25),
                SizedBox(
                  width: 220,
                  height: 220,
                  child: Stack(alignment: Alignment.center, clipBehavior: Clip.none, children: [
                    CustomPaint(size: const Size(220, 220), painter: _Ring(s.seconds / s.durationLimit, ringColor)),
                    if (st == 'recording')
                      AnimatedBuilder(
                        animation: anim,
                        builder: (_, __) => Stack(alignment: Alignment.center, children: [
                          for (final d in [0.0, 0.5])
                            Builder(builder: (_) {
                              final v = (anim.value + d) % 1.0;
                              return Opacity(
                                  opacity: (1 - v) * 0.8,
                                  child: Container(
                                      width: 180 * (1 + v * 0.3),
                                      height: 180 * (1 + v * 0.3),
                                      decoration: BoxDecoration(
                                          shape: BoxShape.circle,
                                          border: Border.all(color: const Color(0x55E85E66)))));
                            })
                        ]),
                      ),
                    Tap(
                      onTap: () => st == 'recording' ? s.pauseRecording() : s.startRecording(),
                      child: Container(
                        width: 155,
                        height: 155,
                        decoration: BoxDecoration(
                            color: btnBg,
                            shape: BoxShape.circle,
                            border: Border.all(color: const Color(0x94FFFFFF), width: 8),
                            boxShadow: [BoxShadow(color: const Color(0xFF5C4382).withOpacity(0.18), blurRadius: 40, offset: const Offset(0, 20))]),
                        child: Center(
                          child: Container(
                            width: 86,
                            height: 86,
                            decoration: BoxDecoration(
                                color: inner,
                                gradient: inner == null
                                    ? const LinearGradient(
                                        begin: Alignment(-0.7, -1), end: Alignment(0.7, 1), colors: [Color(0xFFB99BE8), Color(0xFF926ED1)])
                                    : null,
                                shape: BoxShape.circle),
                            child: Center(child: Ico(icon, size: 40, color: Colors.white)),
                          ),
                        ),
                      ),
                    ),
                  ]),
                ),
                const SizedBox(height: 17),
                Text(lbl, style: noto(13, w: FontWeight.w700)),
                const SizedBox(height: 16),
                SizedBox(
                  height: 57,
                  child: Row(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.center, children: [
                    for (var i = 0; i < 24; i++)
                      Padding(
                        padding: EdgeInsets.only(left: i == 0 ? 0 : 3),
                        child: AnimatedBuilder(
                          animation: anim,
                          builder: (_, __) {
                            final base = 12.0 + ((i * 17) % 38);
                            final h = st == 'recording'
                                ? base * (0.6 + 0.4 * math.sin((anim.value * 2 * math.pi * 1.4) + i * 0.5).abs())
                                : 10.0;
                            return Container(
                                width: 3,
                                height: h,
                                decoration: BoxDecoration(
                                    color: st == 'recording' ? const Color(0xFFDF7A80) : C.purple,
                                    borderRadius: BorderRadius.circular(5)));
                          },
                        ),
                      )
                  ]),
                ),
                const SizedBox(height: 26),
                Opacity(
                  opacity: st == 'ready' && s.seconds == 0 ? 0.35 : 1,
                  child: Tap(
                    onTap: st == 'ready' && s.seconds == 0 ? null : () => s.update(() => s.finishModal = true),
                    child: Column(children: [
                      Container(
                          width: 43,
                          height: 43,
                          decoration: const BoxDecoration(color: C.purpleDeep, shape: BoxShape.circle),
                          child: const Center(child: Ico('check', size: 21, color: Colors.white))),
                      const SizedBox(height: 5),
                      Text('녹음 마치기', style: noto(10, color: C.muted)),
                    ]),
                  ),
                ),
                const SizedBox(height: 34),
              ]),
            ),
          ),
        ),
      ]),
      if (s.finishModal)
        Positioned.fill(
          child: EpisoModal(
            mascot: true,
            title: '정말 녹음을 종료하시겠습니까?',
            body: '종료하면 지금까지의 대화를 확인한 뒤 웹툰을 만들 수 있어요.',
            confirmLabel: '녹음 종료',
            cancel: () => s.update(() => s.finishModal = false),
            confirm: s.finishRecording,
          ),
        ),
    ]);
  }
}

class _Ring extends CustomPainter {
  final double p;
  final Color color;
  _Ring(this.p, this.color);
  @override
  void paint(Canvas c, Size size) {
    final r = size.width / 2 * 0.91;
    final ctr = Offset(size.width / 2, size.height / 2);
    final bg = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 7 * size.width / 200
      ..color = const Color(0xFFEEE8F7);
    c.drawCircle(ctr, r, bg);
    final fg = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 7 * size.width / 200
      ..strokeCap = StrokeCap.round
      ..color = color;
    c.drawArc(Rect.fromCircle(center: ctr, radius: r), -math.pi / 2, 2 * math.pi * p.clamp(0.0, 1.0), false, fg);
  }

  @override
  bool shouldRepaint(_Ring o) => o.p != p || o.color != color;
}

// ───────── review
class ReviewScreen extends StatelessWidget {
  const ReviewScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final total = s.seconds > 72 ? s.seconds : 72;
    return Stack(children: [
      Column(children: [
        Header('녹음 확인', onBack: () => s.go('recording')),
        Expanded(
          child: Scroll(top: 12, bottom: 38, [
            Padding(
              padding: const EdgeInsets.fromLTRB(2, 24, 2, 30),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                eyebrow('대화 기록 완료'),
                Text('이 순간으로\n이야기를 만들까요?', style: noto(29, w: FontWeight.w700, height: 1.32, ls: -1.16)),
                const SizedBox(height: 12),
                Text('녹음이 잘 들리는지 잠깐 확인해 보세요.', style: noto(14, color: C.muted, height: 1.65)),
              ]),
            ),
            Container(
              margin: const EdgeInsets.only(top: 15, bottom: 28),
              padding: const EdgeInsets.all(18),
              decoration: BoxDecoration(
                  color: Colors.white.withOpacity(0.8),
                  borderRadius: BorderRadius.circular(22),
                  border: Border.all(color: const Color(0xFFDDCFED)),
                  boxShadow: [BoxShadow(color: const Color(0xFF4D366B).withOpacity(0.1), blurRadius: 34, offset: const Offset(0, 16))]),
              child: Column(children: [
                Row(children: [
                  Container(
                      width: 40,
                      height: 40,
                      decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(15),
                          gradient: const LinearGradient(
                              begin: Alignment(-0.7, -1), end: Alignment(0.7, 1), colors: [Color(0xFFEEE5FF), Color(0xFFDCEAFF)])),
                      child: const Center(child: Ico('headphones', color: C.purpleDark))),
                  const SizedBox(width: 10),
                  Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('${s.activeGroup.name} 대화', style: noto(13, w: FontWeight.w700)),
                    const SizedBox(height: 2),
                    Text('오늘 · ${fmt(total)}', style: noto(9, color: C.muted)),
                  ]),
                ]),
                Container(
                  height: 60,
                  margin: const EdgeInsets.only(top: 18, bottom: 10),
                  child: Row(crossAxisAlignment: CrossAxisAlignment.center, children: [
                    for (var i = 0; i < 38; i++)
                      Expanded(
                          child: Padding(
                        padding: EdgeInsets.only(left: i == 0 ? 0 : 2),
                        child: Align(
                            child: Container(
                                height: 10.0 + ((i * 13) % 32),
                                decoration: BoxDecoration(color: const Color(0xFFBCA9DA), borderRadius: BorderRadius.circular(5)))),
                      )),
                  ]),
                ),
                Row(children: [
                  Expanded(child: Text(fmt(s.playTime), style: dm(10, w: FontWeight.w600, color: C.muted))),
                  Tap(
                    onTap: s.togglePlay,
                    child: Container(
                        width: 48,
                        height: 48,
                        decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            gradient: const LinearGradient(
                                begin: Alignment(-0.7, -1), end: Alignment(0.7, 1), colors: [Color(0xFFB798E6), Color(0xFF8F6ACD)]),
                            boxShadow: [BoxShadow(color: const Color(0xFF5B3D8B).withOpacity(0.22), blurRadius: 17, offset: const Offset(0, 8))]),
                        child: Center(child: Ico(s.playing ? 'pause' : 'play', color: Colors.white))),
                  ),
                  Expanded(child: Text(fmt(total), textAlign: TextAlign.right, style: dm(10, w: FontWeight.w600, color: C.muted))),
                ]),
              ]),
            ),
            Btn('다시 녹음',
                kind: BtnKind.secondary,
                bg: const Color(0xFFFFF2A8),
                fg: const Color(0xFF594C28),
                border: const Color(0xFFEBD878),
                onTap: () => s.update(() => s.redoModal = true)),
            const SizedBox(height: 10),
            Btn('이 녹음 사용하기', onTap: () => s.go('analysis')),
            const SizedBox(height: 10),
            // 임시: 오류 화면 확인용 (확인 후 삭제)
            Btn('[임시] 오류 페이지 보기', kind: BtnKind.secondary, onTap: () {
              s.go('analysis');
              s.update(() => s.aiError = true);
            }),
          ]),
        ),
      ]),
      if (s.redoModal)
        Positioned.fill(
          child: EpisoModal(
            mascot: true,
            title: '다시 녹음할까요?',
            body: '지금 녹음한 내용은 새 녹음으로 교체돼요.',
            confirmLabel: '다시 녹음',
            cancel: () => s.update(() => s.redoModal = false),
            confirm: () {
              s.update(() {
                s.redoModal = false;
                s.seconds = 0;
                s.playing = false;
                s.playTime = 0;
              });
              s.go('recording');
            },
          ),
        ),
    ]);
  }
}
