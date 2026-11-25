import 'dart:ui';
import 'package:flutter/material.dart';
import '../data.dart';
import '../icons.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets.dart';
import 'part1.dart';
import 'part2.dart';

// ───────── ComicPanel
class ComicPanel extends StatelessWidget {
  final int index;
  final String text, who, image;
  final bool selected, small;
  final double? height;
  final VoidCallback? onTap;
  const ComicPanel(this.index, this.image,
      {super.key, this.text = '', this.who = '', this.selected = false, this.small = false, this.height, this.onTap});
  @override
  Widget build(BuildContext context) {
    const aligns = [Alignment(0, 0), Alignment(-0.44, 0), Alignment(0.44, 0), Alignment(0, 0.36)];
    Widget img = Image.asset(asset(image), fit: BoxFit.cover, alignment: aligns[index % 4], width: double.infinity, height: double.infinity);
    if (index % 4 == 3) img = Transform.scale(scale: 1.08, child: img);
    return Tap(
      onTap: onTap,
      child: Container(
        height: height ?? 200,
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(
            color: const Color(0xFFDDECFF),
            border: selected ? Border.all(color: C.purple, width: 4) : null),
        child: Stack(fit: StackFit.expand, children: [
          img,
          Positioned(
              left: 7,
              top: 7,
              child: Container(
                  width: 20,
                  height: 20,
                  decoration: const BoxDecoration(color: C.purpleDeep, shape: BoxShape.circle),
                  child: Center(child: Text('${index + 1}', style: dm(9, w: FontWeight.w700, color: Colors.white))))),
          if (text.isNotEmpty && !small)
            Positioned(
                top: 15,
                right: 8,
                child: Container(
                  constraints: const BoxConstraints(maxWidth: 108),
                  padding: const EdgeInsets.fromLTRB(8, 7, 8, 7),
                  decoration: BoxDecoration(
                      color: Colors.white,
                      border: Border.all(color: C.purpleDeep, width: 1.5),
                      borderRadius: const BorderRadius.only(
                          topLeft: Radius.circular(12), topRight: Radius.circular(12), bottomRight: Radius.circular(12), bottomLeft: Radius.circular(3)),
                      boxShadow: [BoxShadow(color: const Color(0xFF342E40).withOpacity(0.13), offset: const Offset(2, 3))]),
                  child: Text(text, style: noto(8, w: FontWeight.w700, height: 1.4)),
                )),
          if (who.isNotEmpty && !small)
            Positioned(
                left: 7,
                bottom: 5,
                child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
                    decoration: BoxDecoration(color: Colors.white, border: Border.all(color: const Color(0xFF39323E))),
                    child: Text(who, style: noto(7, w: FontWeight.w700)))),
        ]),
      ),
    );
  }
}

Widget comicGrid(AppState s, {double h = 200}) {
  Widget cell(int i) => Expanded(
      child: SizedBox(
          height: h,
          child: ComicPanel(i, comicStyles[s.selectedStyle].image, height: h, who: s.panelPeople[i], text: s.panelTexts[i])));
  return Container(
    padding: const EdgeInsets.all(7),
    decoration: BoxDecoration(
        color: C.purpleDeep,
        borderRadius: BorderRadius.circular(5),
        boxShadow: [BoxShadow(color: const Color(0xFF372748).withOpacity(0.18), blurRadius: 35, offset: const Offset(0, 17))]),
    child: Column(children: [
      Row(children: [cell(0), const SizedBox(width: 7), cell(1)]),
      const SizedBox(height: 7),
      Row(children: [cell(2), const SizedBox(width: 7), cell(3)]),
    ]),
  );
}

// ───────── speakers
class SpeakersScreen extends StatelessWidget {
  const SpeakersScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    const quotes = ['비 온다, 우산 있는 사람?', '내 우산에 다 들어와!', '진짜 가능한 거 맞아?', '마음만은 가능했지!'];
    final ids = ['me', ...s.participants];
    return Column(children: [
      Header('목소리 연결', onBack: () => s.go('review')),
      Expanded(
        child: Scroll(top: 20, bottom: 38, [
          const StepBar(1, 3),
          introCopy('누구의 목소리일까요?', '목소리를\n연결해 주세요', '샘플을 듣고 실제 참여자와 연결해 주세요.', compact: true),
          for (var idx = 0; idx < s.speakerIds.length; idx++)
            Container(
              margin: const EdgeInsets.only(bottom: 12),
              padding: const EdgeInsets.all(13),
              decoration: BoxDecoration(
                  color: Colors.white.withOpacity(0.8),
                  borderRadius: BorderRadius.circular(17),
                  border: Border.all(color: C.line)),
              child: Column(children: [
                Row(children: [
                  Tap(
                    onTap: () => s.showToast('화자 ${s.speakerIds[idx]}의 목소리 샘플을 재생해요'),
                    child: Container(
                        width: 38,
                        height: 38,
                        decoration: const BoxDecoration(color: C.purple, shape: BoxShape.circle),
                        child: const Center(child: Ico('play', size: 18, color: Colors.white))),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('화자 ${s.speakerIds[idx]}', style: noto(12, w: FontWeight.w700)),
                    const SizedBox(height: 3),
                    Text('“${quotes[idx]}”', style: noto(9, color: C.muted)),
                  ])),
                  Row(children: [
                    for (final h in [16.0, 25.0, 11.0, 16.0])
                      Container(width: 2, height: h, margin: const EdgeInsets.only(left: 2), color: const Color(0xFFC8B9DE))
                  ]),
                ]),
                const SizedBox(height: 13),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(children: [
                    for (final id in ids)
                      Builder(builder: (_) {
                        final f = id == 'me' ? null : allFriends.firstWhere((x) => x.id == id);
                        final nm = f?.name ?? s.displayName;
                        final sel = s.assignments[s.speakerIds[idx]] == id;
                        return Tap(
                          onTap: () => s.assignSpeaker(s.speakerIds[idx], id),
                          child: Container(
                            margin: const EdgeInsets.only(right: 6),
                            padding: const EdgeInsets.fromLTRB(3, 3, 8, 3),
                            decoration: BoxDecoration(
                                color: sel ? C.lavender : Colors.white,
                                borderRadius: BorderRadius.circular(18),
                                border: Border.all(color: sel ? C.purple : C.line)),
                            child: Row(children: [
                              Avatar(nm, color: f?.color ?? const Color(0xFFDDCCFA), size: 29, border: false),
                              const SizedBox(width: 4),
                              Text(nm, style: noto(10, w: sel ? FontWeight.w700 : FontWeight.w400, color: sel ? C.purpleDark : C.ink)),
                              if (sel) ...[const SizedBox(width: 4), const Ico('check', size: 13, color: C.purpleDark)],
                            ]),
                          ),
                        );
                      }),
                  ]),
                ),
              ]),
            ),
          const SizedBox(height: 4),
          Btn('목소리 연결 완료', onTap: s.allSpeakersAssigned ? () => s.go('scenes') : null),
        ]),
      ),
    ]);
  }
}

// ───────── scenes
class ScenesScreen extends StatelessWidget {
  const ScenesScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    return Column(children: [
      Header('장면 고르기', onBack: () => s.go('speakers')),
      Expanded(
        child: Scroll(top: 20, bottom: 38, [
          const StepBar(2, 3),
          introCopy('기억하고 싶은 한 장면', 'AI가 발견한\n우리의 순간이에요', '웹툰으로 만들 장면 하나를 골라 주세요.', compact: true),
          for (var idx = 0; idx < scenes.length; idx++)
            Builder(builder: (_) {
              final sc = scenes[idx];
              final sel = s.selectedScene == idx;
              return Tap(
                onTap: () => s.update(() => s.selectedScene = idx),
                child: Container(
                  margin: const EdgeInsets.only(bottom: 14),
                  padding: EdgeInsets.all(sel ? 16 : 17),
                  decoration: BoxDecoration(
                      gradient: sel
                          ? const LinearGradient(begin: Alignment(-0.7, -1), end: Alignment(0.7, 1), colors: [Color(0xFFFBF8FF), Color(0xFFEEE5FF)])
                          : null,
                      color: sel ? null : Colors.white.withOpacity(0.8),
                      borderRadius: BorderRadius.circular(24),
                      border: Border.all(color: sel ? const Color(0xFFA882DB) : const Color(0xFFDFD2ED), width: sel ? 2 : 1),
                      boxShadow: [
                        BoxShadow(
                            color: (sel ? const Color(0xFF6B4B9B) : const Color(0xFF533C74)).withOpacity(sel ? 0.14 : 0.07),
                            blurRadius: sel ? 30 : 25,
                            offset: Offset(0, sel ? 14 : 11))
                      ]),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Text('${idx + 1}'.padLeft(2, '0'), style: dm(20, w: FontWeight.w800, color: C.purple)),
                      const SizedBox(width: 9),
                      const Ico('clock', size: 13, color: C.muted),
                      const SizedBox(width: 3),
                      Text(sc.time, style: noto(9, color: C.muted)),
                      const Spacer(),
                      Container(
                          width: 22,
                          height: 22,
                          decoration: BoxDecoration(
                              color: sel ? C.purple : null,
                              shape: BoxShape.circle,
                              border: Border.all(color: sel ? C.purple : const Color(0xFFD8D1DD))),
                          child: sel ? const Center(child: Ico('check', size: 15, color: Colors.white)) : null),
                    ]),
                    const SizedBox(height: 11),
                    Text(sc.title, style: noto(16, w: FontWeight.w700)),
                    const SizedBox(height: 9),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                          color: const Color(0xFFFFFBEA),
                          border: Border.all(color: const Color(0xFFEEE0B5)),
                          borderRadius: const BorderRadius.only(
                              topLeft: Radius.circular(16), topRight: Radius.circular(16), bottomRight: Radius.circular(16), bottomLeft: Radius.circular(5))),
                      child: Text(sc.quote, style: noto(11, height: 1.6)),
                    ),
                    const SizedBox(height: 12),
                    Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      const Ico('spark', size: 15, color: C.muted),
                      const SizedBox(width: 5),
                      Expanded(child: Text(sc.why, style: noto(9, color: C.muted, height: 1.5))),
                    ]),
                  ]),
                ),
              );
            }),
          const SizedBox(height: 8),
          Btn('이 장면으로 만들기', onTap: s.selectedScene == null ? null : () => s.go('styles')),
        ]),
      ),
    ]);
  }
}

// ───────── styles
class StylesScreen extends StatelessWidget {
  const StylesScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    Widget preview(int i, {double? h = 130}) {
      final sel = s.selectedStyle == i;
      return Container(
        height: h,
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(borderRadius: BorderRadius.circular(16)),
        child: Stack(fit: StackFit.expand, children: [
          Image.asset(asset(comicStyles[i].image), fit: BoxFit.cover),
          Positioned(
              right: 8,
              top: 8,
              child: Container(
                  width: 23,
                  height: 23,
                  decoration: BoxDecoration(color: sel ? C.purple : Colors.white, shape: BoxShape.circle),
                  child: sel ? const Center(child: Ico('check', size: 15, color: Colors.white)) : null)),
        ]),
      );
    }

    Widget card(int i, Widget child) {
      final sel = s.selectedStyle == i;
      return Tap(
        onTap: () => s.update(() => s.selectedStyle = i),
        child: Container(
          padding: EdgeInsets.all(sel ? 7 : 8),
          decoration: BoxDecoration(
              color: const Color(0xE6FFF9CD),
              borderRadius: BorderRadius.circular(23),
              border: Border.all(color: sel ? const Color(0xFF9F78D7) : const Color(0xFFEADF9D), width: sel ? 2 : 1),
              boxShadow: [
                BoxShadow(
                    color: (sel ? const Color(0xFF694899) : const Color(0xFF7E672C)).withOpacity(sel ? 0.14 : 0.08),
                    blurRadius: sel ? 28 : 25,
                    offset: Offset(0, sel ? 14 : 11)),
                if (sel) BoxShadow(color: const Color(0xFFCEB8F0).withOpacity(0.38), spreadRadius: 3)
              ]),
          child: child,
        ),
      );
    }

    Widget txt(int i) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Padding(
              padding: const EdgeInsets.fromLTRB(3, 10, 3, 3),
              child: Text(comicStyles[i].name, style: noto(12, w: FontWeight.w700))),
          Padding(
              padding: const EdgeInsets.fromLTRB(3, 0, 3, 5),
              child: Text(comicStyles[i].desc, style: noto(9, color: C.muted))),
        ]);

    return Column(children: [
      Header('그림체 고르기', onBack: () => s.go('scenes')),
      Expanded(
        child: Scroll(top: 20, bottom: 38, [
          const StepBar(3, 3),
          introCopy('이야기의 분위기', '어떤 모습으로\n기억할까요?', '같은 장면도 그림체에 따라 다른 감정으로 남아요.', compact: true),
          Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Expanded(child: card(0, Column(crossAxisAlignment: CrossAxisAlignment.start, children: [preview(0), txt(0)]))),
            const SizedBox(width: 14),
            Expanded(child: card(1, Column(crossAxisAlignment: CrossAxisAlignment.start, children: [preview(1), txt(1)]))),
          ]),
          const SizedBox(height: 14),
          card(
              2,
              Row(children: [
                Expanded(flex: 46, child: preview(2, h: 130)),
                const SizedBox(width: 12),
                Expanded(flex: 54, child: txt(2)),
              ])),
          const SizedBox(height: 25),
          Btn('웹툰 만들기', icon: 'spark', onTap: () => s.go('generation')),
        ]),
      ),
    ]);
  }
}

// ───────── loading screens
const _loadBg = BoxDecoration(
    gradient: LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [Color(0xFFD9D0FF), Color(0xFFCBDCFF), Color(0xFFEEE7FF)],
        stops: [0, 0.46, 1]));

Widget _floatImg(String path, {double? w, BoxFit fit = BoxFit.contain}) =>
    Image.asset(asset(path), width: w, fit: fit);

class LoadingScreen extends StatefulWidget {
  final bool generation;
  const LoadingScreen(this.generation, {super.key});
  @override
  State<LoadingScreen> createState() => _LoadingState();
}

class _LoadingState extends State<LoadingScreen> with SingleTickerProviderStateMixin {
  late final AnimationController a =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 3800))..repeat(reverse: true);
  @override
  void dispose() {
    a.dispose();
    super.dispose();
  }

  Widget _stage(String icon, String label, {bool complete = false, bool active = false}) => Expanded(
        child: Column(children: [
          Container(
            width: 47,
            height: 47,
            decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(19),
                color: active ? null : const Color(0xE6F5F0FF),
                gradient: active
                    ? const LinearGradient(begin: Alignment(-0.7, -1), end: Alignment(0.7, 1), colors: [Color(0xFFC7A9F4), Color(0xFF9F78DF)])
                    : null,
                boxShadow: active
                    ? [BoxShadow(color: const Color(0xFF714EA9).withOpacity(0.22), blurRadius: 16, offset: const Offset(0, 8))]
                    : null),
            child: Stack(clipBehavior: Clip.none, alignment: Alignment.center, children: [
              active
                  ? SizedBox(
                      width: 21,
                      height: 21,
                      child: GridView.count(
                          crossAxisCount: 2,
                          mainAxisSpacing: 3,
                          crossAxisSpacing: 3,
                          padding: EdgeInsets.zero,
                          physics: const NeverScrollableScrollPhysics(),
                          children: List.generate(4, (_) => Container(decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(3))))))
                  : Ico(icon, size: 21, color: const Color(0xFFAD91DC)),
              if (complete)
                Positioned(
                    right: -4,
                    bottom: -4,
                    child: Container(
                        width: 18,
                        height: 18,
                        decoration: BoxDecoration(color: const Color(0xFFA88ADB), shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 2)),
                        child: const Center(child: Ico('check', size: 10, color: Colors.white)))),
            ]),
          ),
          const SizedBox(height: 10),
          Text(label, style: noto(10, w: FontWeight.w700, color: active ? const Color(0xFF7050AA) : const Color(0xFF78688D))),
        ]),
      );

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final top = topInset(context);
    if (s.aiError) {
      return Container(
        decoration: _loadBg,
        padding: const EdgeInsets.symmetric(horizontal: 22),
        child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
          Container(
              width: 80,
              height: 80,
              margin: const EdgeInsets.only(bottom: 25),
              decoration: const BoxDecoration(color: Color(0xFFFDEBEE), shape: BoxShape.circle),
              child: const Center(child: Ico('close', size: 30, color: C.red))),
          eyebrow('잠시 문제가 생겼어요'),
          Text(widget.generation ? '웹툰을 만들지 못했어요' : '대화를 분석하지 못했어요',
              textAlign: TextAlign.center, style: noto(26, w: FontWeight.w700, color: const Color(0xFF594178), ls: -1)),
          const SizedBox(height: 14),
          Text('연결 상태를 확인하고 다시 시도해 주세요.\n녹음과 선택한 내용은 안전하게 남아 있어요.',
              textAlign: TextAlign.center, style: noto(13, color: C.muted, height: 1.65)),
          const SizedBox(height: 30),
          Btn('다시 시도하기', onTap: () => s.go(widget.generation ? 'generation' : 'analysis')),
          const SizedBox(height: 5),
          Btn('이전 화면으로', kind: BtnKind.ghost, onTap: () => s.go(widget.generation ? 'styles' : 'review')),
        ]),
      );
    }
    final tall = MediaQuery.of(context).size.height > 740;
    final cloud = Positioned(
        left: 0,
        right: 0,
        top: widget.generation ? 116 : 70,
        child: Opacity(opacity: widget.generation ? 0.78 : 0.62, child: _floatImg('generation-loading/edge-clouds.png', w: 430)));
    final errBtn = Positioned(
        right: 0,
        top: top,
        width: 56,
        height: 56,
        child: GestureDetector(behavior: HitTestBehavior.opaque, onTap: () => s.update(() => s.aiError = true)));
    if (!widget.generation) {
      return Container(
        decoration: _loadBg,
        child: Stack(children: [
          cloud,
          Padding(
            padding: EdgeInsets.fromLTRB(22, tall ? 62 : (48 > top ? 48 : top), 22, tall ? 70 : 22),
            child: Column(children: [
              _heroWrap(tall,
                AnimatedBuilder(
                    animation: a,
                    builder: (_, __) => Transform.translate(
                        offset: Offset(0, -8 * Curves.easeInOut.transform(a.value)),
                        child: Transform.scale(scale: 1.09, child: _floatImg('analysis-loading/conversation-search.png')))),
              ),
              if (!tall) const Spacer(),
              Container(
                constraints: const BoxConstraints(minHeight: 38),
                padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 8),
                decoration: BoxDecoration(
                    color: Colors.white.withOpacity(0.64),
                    borderRadius: BorderRadius.circular(999),
                    border: Border.all(color: Colors.white.withOpacity(0.74))),
                child: Row(mainAxisSize: MainAxisSize.min, children: [
                  Text('AI 대화 분석실', style: noto(12, w: FontWeight.w800, color: const Color(0xFF7153A1))),
                  const SizedBox(width: 5),
                  const Ico('spark', size: 15, color: Color(0xFF7153A1)),
                ]),
              ),
              SizedBox(height: tall ? 22 : 14),
              Text('대화 속 반짝이는 순간을\n찾고 있어요',
                  textAlign: TextAlign.center, style: noto(tall ? 27 : 23, w: FontWeight.w700, color: const Color(0xFF594178), height: 1.42, ls: tall ? -1.08 : -0.92)),
              const SizedBox(height: 13),
              Text('목소리를 구분하고 기억하고 싶은 장면을 살펴보고 있어요.',
                  textAlign: TextAlign.center, style: noto(tall ? 12 : 11, color: const Color(0xFF76658C), height: 1.7)),
              SizedBox(height: tall ? 27 : 17),
              SpeechCard(
                bg: Colors.white.withOpacity(0.65),
                border: Colors.white.withOpacity(0.76),
                radius: 20,
                tailRight: 190,
                padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
                child: Row(mainAxisSize: MainAxisSize.min, children: [
                  _Typing(a),
                  const SizedBox(width: 10),
                  Text('대화를 차근차근 읽는 중...', style: noto(11, w: FontWeight.w700, color: const Color(0xFF66517F))),
                ]),
              ),
              SizedBox(height: tall ? 29 : 22),
              _Track(a, 76, 13),
              const SizedBox(height: 14),
            ]),
          ),
          errBtn,
        ]),
      );
    }
    return Container(
      decoration: _loadBg,
      child: Stack(children: [
        cloud,
        Padding(
          padding: EdgeInsets.only(top: tall ? 88 : (88 > top + 18 ? 88 : top + 18)),
          child: Column(children: [
            brandLogo(inverse: true, height: 40),
            SizedBox(height: tall ? 10 : 5),
            Text('우리의 이야기가 웹툰이 되는 중...',
                style: noto(14, w: FontWeight.w600, color: Colors.white.withOpacity(0.94), ls: -0.28,
                    shadows: [Shadow(color: const Color(0xFF5A4485).withOpacity(0.2), blurRadius: 8, offset: const Offset(0, 2))])),
            Transform.translate(
              offset: Offset(0, tall ? 46 : 30),
              child: SizedBox(
                height: tall ? 304 : 250,
                width: tall ? 398 : double.infinity,
                child: AnimatedBuilder(
                  animation: a,
                  builder: (_, __) {
                    final t = Curves.easeInOut.transform(a.value);
                    return LayoutBuilder(builder: (c, b) {
                      final w = b.maxWidth;
                      return Stack(clipBehavior: Clip.none, children: [
                        Positioned(left: w * (tall ? 0.03 : 0.05), top: tall ? 57 : 45, width: w * (tall ? 0.94 : 0.9), child: Opacity(opacity: 0.8 + 0.2 * t, child: _floatImg('generation-loading/glowing-orbit.png'))),
                        Positioned(left: w * (tall ? 0.27 : 0.28), top: -2 + 6 * t, width: w * (tall ? 0.46 : 0.44), child: _floatImg('generation-loading/star-character.png')),
                        Positioned(left: w * (tall ? 0.145 : 0.16), top: (tall ? 49 : 40) - 8 * t, width: w * (tall ? 0.71 : 0.68), child: _floatImg('generation-loading/comic-pages.png')),
                        Positioned(left: w * (tall ? 0.03 : 0.045), bottom: tall ? 10 : 8, width: w * (tall ? 0.94 : 0.91), child: _floatImg('generation-loading/front-clouds.png')),
                      ]);
                    });
                  },
                ),
              ),
            ),
          ]),
        ),
        Positioned(
          left: 22,
          right: 22,
          bottom: tall ? 28 : 15,
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Row(mainAxisAlignment: MainAxisAlignment.center, children: [
              Text('대화를 웹툰으로 변환하고 있어요', style: noto(15, w: FontWeight.w700, color: const Color(0xFF5D477D), ls: -0.45)),
              const SizedBox(width: 5),
              const Ico('spark', size: 18, color: Color(0xFF8E6DCC)),
            ]),
            const SizedBox(height: 11),
            _Track(a, 36, 13, bordered: true),
            const SizedBox(height: 11),
            ClipRRect(
              borderRadius: BorderRadius.circular(29),
              child: BackdropFilter(
                filter: ImageFilter.blur(sigmaX: 9, sigmaY: 9),
                child: Container(
                  constraints: BoxConstraints(minHeight: tall ? 132 : 110),
                  padding: EdgeInsets.fromLTRB(12, tall ? 17 : 11, 12, tall ? 15 : 11),
                  decoration: BoxDecoration(
                      color: Colors.white.withOpacity(0.58),
                      borderRadius: BorderRadius.circular(29),
                      border: Border.all(color: Colors.white.withOpacity(0.72)),
                      boxShadow: [BoxShadow(color: const Color(0xFF634890).withOpacity(0.12), blurRadius: 30, offset: const Offset(0, 12))]),
                  child: Row(crossAxisAlignment: CrossAxisAlignment.center, children: [
                    _stage('mic', '음성 분석', complete: true),
                    const Ico('chevron', size: 15, color: Color(0xFFA995C9)),
                    _stage('book', '주요 장면 선정', complete: true),
                    const Ico('chevron', size: 15, color: Color(0xFFA995C9)),
                    _stage('', '웹툰 생성', active: true),
                  ]),
                ),
              ),
            ),
          ]),
        ),
        errBtn,
      ]),
    );
  }
}

class _Typing extends StatelessWidget {
  final Animation<double> a;
  const _Typing(this.a);
  @override
  Widget build(BuildContext context) => AnimatedBuilder(
      animation: a,
      builder: (_, __) => Row(children: [
            for (var i = 0; i < 3; i++)
              Container(
                  width: 5,
                  height: 5,
                  margin: EdgeInsets.only(left: i == 0 ? 0 : 3),
                  decoration: BoxDecoration(
                      color: const Color(0xFF9B7CD6).withOpacity(0.35 + 0.65 * ((a.value + i * 0.3) % 1.0)),
                      shape: BoxShape.circle))
          ]));
}

class _Track extends StatelessWidget {
  final Animation<double> a;
  final double inset, h;
  final bool bordered;
  const _Track(this.a, this.inset, this.h, {this.bordered = false});
  @override
  Widget build(BuildContext context) => Container(
        margin: EdgeInsets.symmetric(horizontal: bordered ? 18 : 38),
        height: h,
        padding: EdgeInsets.all(bordered ? 0 : 3),
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(
            color: Colors.white.withOpacity(bordered ? 0.46 : 0.52),
            borderRadius: BorderRadius.circular(999),
            border: Border.all(color: Colors.white.withOpacity(bordered ? 0.72 : 0.76), width: bordered ? 4 : 1)),
        child: LayoutBuilder(
            builder: (c, b) => AnimatedBuilder(
                animation: a,
                builder: (_, __) {
                  final w = bordered ? b.maxWidth * 0.42 : b.maxWidth * (0.12 + 0.88 * Curves.easeInOut.transform(a.value));
                  final x = bordered ? -w + (b.maxWidth + w) * a.value : 0.0;
                  return Stack(children: [
                    Positioned(
                        left: x,
                        top: 0,
                        bottom: 0,
                        width: w,
                        child: Container(
                            decoration: BoxDecoration(
                                borderRadius: BorderRadius.circular(999),
                                gradient: LinearGradient(
                                    colors: bordered
                                        ? const [Color(0x00A77DE8), Color(0xFFA77DE8), Color(0xFFC19BF4), Color(0x00C19BF4)]
                                        : const [Color(0xFFC8AFF2), Color(0xFFA98ADD)]))))
                  ]);
                })),
      );
}

// ───────── result
class ResultScreen extends StatelessWidget {
  const ResultScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final sc = scenes[s.selectedScene ?? 0];
    return Column(children: [
      Header('완성된 웹툰', onBack: () => s.go('styles'), right: IconBtn('more', onTap: () {})),
      Expanded(
        child: Stack(children: [
          SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(22, 0, 22, 130),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(2, 26, 2, 18),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('망원동 삼총사 · 새로운 에피소드', style: noto(10, w: FontWeight.w800, color: C.purpleDark)),
                  const SizedBox(height: 8),
                  Text(sc.title, style: noto(23, w: FontWeight.w700, ls: -0.8)),
                  const SizedBox(height: 6),
                  Text(comicStyles[s.selectedStyle].name, style: noto(11, color: C.muted)),
                ]),
              ),
              comicGrid(s),
            ]),
          ),
          Positioned(
            left: 0,
            right: 0,
            bottom: 0,
            child: Container(
              padding: const EdgeInsets.fromLTRB(22, 22, 22, 22),
              decoration: BoxDecoration(
                  gradient: LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      colors: [const Color(0xFFF7F3FF).withOpacity(0), const Color(0xFFF7F3FF)],
                      stops: const [0, 0.35])),
              child: Row(children: [
                Expanded(child: Btn('수정하기', kind: BtnKind.secondary, icon: 'edit', onTap: () => s.go('edit'))),
                const SizedBox(width: 10),
                Expanded(child: Btn('저장하기', icon: 'check', onTap: s.saveComic)),
              ]),
            ),
          ),
        ]),
      ),
    ]);
  }
}

// ───────── edit
class EditScreen extends StatefulWidget {
  const EditScreen({super.key});
  @override
  State<EditScreen> createState() => _EditState();
}

class _EditState extends State<EditScreen> {
  final c = TextEditingController();
  int shown = -1;
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final i = s.editingPanel;
    if (shown != i) {
      c.text = s.panelTexts[i];
      shown = i;
    }
    final img = comicStyles[s.selectedStyle].image;
    return Column(children: [
      Header('패널 수정', onBack: () => s.go('result')),
      Expanded(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(22, 18, 22, 32),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Container(
              padding: const EdgeInsets.all(7),
              decoration: BoxDecoration(color: C.purpleDeep, borderRadius: BorderRadius.circular(16)),
              child: Row(children: [
                for (var k = 0; k < 4; k++) ...[
                  if (k > 0) const SizedBox(width: 7),
                  Expanded(child: ComicPanel(k, img, small: true, height: 78, selected: i == k, onTap: () => s.update(() => s.editingPanel = k))),
                ]
              ]),
            ),
            const SizedBox(height: 18),
            Center(
              child: Container(
                  width: 185,
                  padding: const EdgeInsets.all(7),
                  decoration: BoxDecoration(color: C.purpleDeep, borderRadius: BorderRadius.circular(16)),
                  child: ComicPanel(i, img, height: 220, who: s.panelPeople[i], text: s.panelTexts[i])),
            ),
            const SizedBox(height: 18),
            Row(children: [
              Expanded(
                  child: Container(
                      height: 40,
                      alignment: Alignment.center,
                      decoration: const BoxDecoration(border: Border(bottom: BorderSide(color: C.purple, width: 2))),
                      child: Text('대사 수정', style: noto(13, w: FontWeight.w700, color: C.purpleDark)))),
              Expanded(
                  child: Tap(
                      onTap: () => s.showToast('인물 변경 메뉴를 열었어요'),
                      child: Container(
                          height: 40,
                          alignment: Alignment.center,
                          decoration: const BoxDecoration(border: Border(bottom: BorderSide(color: C.line))),
                          child: Text('인물 변경', style: noto(13, color: C.muted))))),
            ]),
            const SizedBox(height: 20),
            Text('말풍선 대사', style: noto(13, w: FontWeight.w700, color: const Color(0xFF4C3C5A))),
            const SizedBox(height: 9),
            TextField(
              controller: c,
              maxLength: 40,
              maxLines: 3,
              onChanged: (v) => s.update(() => s.panelTexts[i] = v),
              style: noto(14),
              decoration: InputDecoration(
                  counterText: '${c.text.length}/40',
                  counterStyle: noto(10, color: C.muted),
                  filled: true,
                  fillColor: Colors.white,
                  enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: Color(0xFFDED8E4))),
                  focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: C.purple))),
            ),
            const SizedBox(height: 12),
            Text('말하는 사람', style: noto(13, w: FontWeight.w700, color: const Color(0xFF4C3C5A))),
            const SizedBox(height: 9),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(14), border: Border.all(color: const Color(0xFFDED8E4))),
              child: DropdownButton<String>(
                value: s.panelPeople[i],
                isExpanded: true,
                underline: const SizedBox(),
                style: noto(14),
                items: [for (final n in ['민지', '소연', '지훈']) DropdownMenuItem(value: n, child: Text(n))],
                onChanged: (v) => s.update(() => s.panelPeople[i] = v!),
              ),
            ),
            const SizedBox(height: 24),
            Btn('수정 내용 적용하기', onTap: () {
              s.showToast('${i + 1}번 패널에 수정 내용을 반영했어요');
              s.go('result');
            }),
          ]),
        ),
      ),
    ]);
  }
}

Widget _heroWrap(bool tall, Widget child) => tall
    ? Expanded(
        child: LayoutBuilder(
            builder: (c, b) => Center(
                child: SizedBox(
                    width: b.maxWidth + 28,
                    height: b.maxHeight < 340 ? b.maxHeight : 340,
                    child: child))))
    : SizedBox(height: 225, width: double.infinity, child: child);
