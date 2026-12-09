
import 'dart:ui';
import 'package:flutter/material.dart';
import 'data/api_client.dart';
import 'icons.dart';
import 'state.dart';
import 'theme.dart';

/// 앱 전역 상태 접근용 InheritedNotifier
class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState state, required super.child})
      : super(notifier: state);
  static AppState of(BuildContext c) =>
      c.dependOnInheritedWidgetOfExactType<AppScope>()!.notifier!;
}

double topInset(BuildContext c) {
  final p = MediaQuery.of(c).padding.top;
  return p > 44 ? p : 44;
}

Widget brandLogo({bool inverse = false, double? width, double? height}) =>
    Image.asset(asset(inverse ? 'episo-logo-white.png' : 'episo-logo-black.png'),
        width: width, height: height, fit: BoxFit.contain);

/// CSS .btn
enum BtnKind { primary, secondary, ghost, danger }

class Btn extends StatefulWidget {
  final String label;
  final VoidCallback? onTap;
  final BtnKind kind;
  final String? icon;
  final bool secondaryTheme;
  final Gradient? gradient;
  final Color? bg, fg, border;
  final double radius, minH;
  const Btn(this.label,
      {super.key,
      this.onTap,
      this.kind = BtnKind.primary,
      this.icon,
      this.secondaryTheme = true,
      this.gradient,
      this.bg,
      this.fg,
      this.border,
      this.radius = 19,
      this.minH = 56});
  @override
  State<Btn> createState() => _BtnState();
}

class _BtnState extends State<Btn> {
  bool down = false;
  @override
  Widget build(BuildContext context) {
    final disabled = widget.onTap == null;
    Color bg;
    Color fg;
    Color border = Colors.transparent;
    Gradient? grad = widget.gradient;
    List<BoxShadow> sh = [];
    switch (widget.kind) {
      case BtnKind.primary:
        if (widget.secondaryTheme) {
          grad ??= const LinearGradient(
              begin: Alignment(-0.7, -1),
              end: Alignment(0.7, 1),
              colors: [Color(0xFFB89BE7), Color(0xFF9672D4)]);
          bg = C.purple;
          fg = Colors.white;
          border = Colors.white.withOpacity(0.55);
          sh = [
            BoxShadow(
                color: const Color(0xFF674A97).withOpacity(0.2),
                blurRadius: 24,
                offset: const Offset(0, 12))
          ];
        } else {
          bg = C.purple;
          fg = C.purpleDeep;
          sh = [
            BoxShadow(
                color: const Color(0xFF746092).withOpacity(0.16),
                blurRadius: 20,
                offset: const Offset(0, 8))
          ];
        }
        break;
      case BtnKind.secondary:
        bg = widget.secondaryTheme ? Colors.white.withOpacity(0.82) : Colors.white;
        border = widget.secondaryTheme ? const Color(0xFFDDD0EE) : const Color(0xFFE2DCED);
        fg = widget.secondaryTheme ? const Color(0xFF59416F) : C.ink;
        break;
      case BtnKind.ghost:
        bg = Colors.transparent;
        fg = C.muted;
        break;
      case BtnKind.danger:
        bg = C.red;
        fg = Colors.white;
        break;
    }
    if (widget.bg != null) bg = widget.bg!;
    if (widget.fg != null) fg = widget.fg!;
    if (widget.border != null) border = widget.border!;
    if (disabled) {
      bg = const Color(0xFFE8E5EB);
      fg = const Color(0xFFAAA4AF);
      grad = null;
      sh = [];
      border = Colors.transparent;
    }
    return GestureDetector(
      onTapDown: (_) => setState(() => down = true),
      onTapCancel: () => setState(() => down = false),
      onTapUp: (_) => setState(() => down = false),
      onTap: widget.onTap,
      child: AnimatedScale(
        scale: down && !disabled ? 0.98 : 1,
        duration: const Duration(milliseconds: 120),
        child: Container(
          constraints: BoxConstraints(minHeight: widget.minH),
          width: double.infinity,
          decoration: BoxDecoration(
              color: grad == null ? bg : null,
              gradient: grad,
              borderRadius: BorderRadius.circular(widget.radius),
              border: Border.all(color: border),
              boxShadow: sh),
          alignment: Alignment.center,
          padding: const EdgeInsets.symmetric(horizontal: 12),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            if (widget.icon != null) ...[
              Ico(widget.icon!, size: 19, color: fg),
              const SizedBox(width: 8)
            ],
            Flexible(
                child: Text(widget.label,
                    textAlign: TextAlign.center,
                    style: noto(15, w: FontWeight.w700, color: fg))),
          ]),
        ),
      ),
    );
  }
}

class Avatar extends StatelessWidget {
  final String name;
  final Color color;
  final ImageProvider? image;
  final double size;
  final bool border;
  final String? photoUrl; // 서버 사진 경로 (있으면 토큰 헤더와 함께 받아 보여 준다)
  const Avatar(this.name,
      {super.key,
      this.color = const Color(0xFFDDCCFA),
      this.image,
      this.photoUrl,
      this.size = 44,
      this.border = true});
  ImageProvider? _remote() {
    final u = photoUrl;
    if (u == null || !ApiClient.instance.enabled) return null;
    return NetworkImage(ApiClient.instance.url(u), headers: ApiClient.instance.authHeaders);
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
          color: color,
          shape: BoxShape.circle,
          border: border
              ? Border.all(color: Colors.white.withOpacity(0.8), width: 2)
              : null,
          image: (image ?? _remote()) != null
              ? DecorationImage(image: (image ?? _remote())!, fit: BoxFit.cover)
              : null),
      alignment: Alignment.center,
      child: image != null
          ? null
          : Text(name.isEmpty ? '' : name.substring(name.length - 1),
              style: noto(size * 0.32,
                  w: FontWeight.w800, color: const Color(0xFF504664))),
    );
  }
}

class IconBtn extends StatelessWidget {
  final String icon;
  final VoidCallback? onTap;
  final Color color;
  final double size;
  const IconBtn(this.icon, {super.key, this.onTap, this.color = C.ink, this.size = 40});
  @override
  Widget build(BuildContext context) => GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: onTap,
      child: SizedBox(
          width: size, height: size, child: Center(child: Ico(icon, color: color))));
}

/// .topbar
class Header extends StatelessWidget {
  final String title;
  final VoidCallback? onBack;
  final Widget? right;
  final bool tall; // secondary/profile: 112px
  final bool transparent;
  final Color titleColor, iconColor;
  const Header(this.title,
      {super.key,
      this.onBack,
      this.right,
      this.tall = true,
      this.transparent = true,
      this.titleColor = const Color(0xFF443457),
      this.iconColor = const Color(0xFF654991)});
  @override
  Widget build(BuildContext context) {
    final top = tall ? topInset(context) : 0.0;
    final bar = Container(
      height: (tall ? top + 68 : 62),
      padding: EdgeInsets.fromLTRB(12, top, 12, 0),
      decoration: BoxDecoration(
        color: transparent ? Colors.transparent : const Color(0xFFF7F3FF).withOpacity(0.82),
        border: transparent
            ? null
            : Border(
                bottom: BorderSide(color: const Color(0xFFD2C1EB).withOpacity(0.55))),
        boxShadow: transparent
            ? null
            : [
                BoxShadow(
                    color: const Color(0xFF584279).withOpacity(0.06),
                    blurRadius: 22,
                    offset: const Offset(0, 7))
              ],
      ),
      child: Row(children: [
        SizedBox(
            width: 50,
            child: onBack != null
                ? Align(
                    alignment: Alignment.centerLeft,
                    child: IconBtn('back', onTap: () => AppScope.of(context).navBack(onBack!), color: iconColor))
                : null),
        Expanded(
            child: Text(title,
                textAlign: TextAlign.center,
                style: noto(17, w: FontWeight.w700, color: titleColor, ls: -0.43))),
        SizedBox(
            width: 50,
            child: Align(alignment: Alignment.centerRight, child: right)),
      ]),
    );
    if (transparent) return bar;
    return ClipRect(
        child: BackdropFilter(
            filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18), child: bar));
  }
}

class StepBar extends StatelessWidget {
  final int current, total;
  final bool pill;
  const StepBar(this.current, this.total, {super.key, this.pill = true});
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: pill ? const EdgeInsets.symmetric(horizontal: 11, vertical: 8) : null,
      decoration: pill
          ? BoxDecoration(
              color: Colors.white.withOpacity(0.72),
              borderRadius: BorderRadius.circular(999),
              border: Border.all(color: const Color(0xFFD8C9EF).withOpacity(0.72)))
          : null,
      child: Row(children: [
        Text('$current/$total', style: dm(11, color: C.purpleDark)),
        const SizedBox(width: 10),
        Expanded(
            child: Row(children: [
          for (var i = 0; i < total; i++) ...[
            if (i > 0) const SizedBox(width: 5),
            Expanded(
                child: Container(
                    height: 3,
                    decoration: BoxDecoration(
                        color: i < current ? C.purple : const Color(0xFFECE8F0),
                        borderRadius: BorderRadius.circular(10)))),
          ]
        ])),
      ]),
    );
  }
}

class CheckControl extends StatelessWidget {
  final bool checked;
  final VoidCallback? onTap;
  final Color? activeColor, borderColor;
  final double size, radius;
  const CheckControl(this.checked,
      {super.key, this.onTap, this.activeColor, this.borderColor, this.size = 23, this.radius = 8});
  @override
  Widget build(BuildContext context) {
    final a = activeColor ?? C.purple;
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
            color: checked ? a : Colors.white,
            borderRadius: BorderRadius.circular(radius),
            border: Border.all(
                color: checked ? a : (borderColor ?? const Color(0xFFCEC7D4)),
                width: 1.5)),
        child: checked ? const Center(child: Ico('check', size: 15, color: Colors.white)) : null,
      ),
    );
  }
}

/// 말풍선 카드 (speech-card): 하단 꼬리 포함
class SpeechCard extends StatelessWidget {
  final Widget child;
  final Color bg, border;
  final EdgeInsets padding;
  final double radius, tailRight;
  const SpeechCard(
      {super.key,
      required this.child,
      this.bg = const Color(0xFFFFFBE7),
      this.border = const Color(0xFFFFE5A0),
      this.padding = const EdgeInsets.fromLTRB(20, 19, 17, 18),
      this.radius = 30,
      this.tailRight = 34});
  @override
  Widget build(BuildContext context) {
    return Stack(clipBehavior: Clip.none, children: [
      Positioned(
          right: tailRight,
          bottom: -9,
          child: Transform.rotate(
              angle: 0.7853981,
              child: Container(
                  width: 19,
                  height: 19,
                  decoration: BoxDecoration(
                      color: bg,
                      border: Border(
                          right: BorderSide(color: border),
                          bottom: BorderSide(color: border)),
                      borderRadius: const BorderRadius.only(bottomRight: Radius.circular(5)))))),
      Container(
        padding: padding,
        decoration: BoxDecoration(
            color: bg,
            borderRadius: BorderRadius.circular(radius),
            border: Border.all(color: border),
            boxShadow: [
              BoxShadow(
                  color: const Color(0xFF9E7ECF).withOpacity(0.18),
                  blurRadius: 26,
                  offset: const Offset(0, 12))
            ]),
        child: child,
      ),
    ]);
  }
}

class BubbleTail extends CustomPainter {
  final Color color, border;
  BubbleTail(this.color, this.border);
  @override
  void paint(Canvas c, Size s) {
    final p = Path()..moveTo(0, 0)..lineTo(s.width / 2, s.height)..lineTo(s.width, 0);
    c.drawPath(p, Paint()..color = color);
    c.drawPath(p, Paint()..color = border..style = PaintingStyle.stroke..strokeWidth = 1.2);
    c.drawLine(const Offset(1.5, 0), Offset(s.width - 1.5, 0), Paint()..color = color..strokeWidth = 2.5);
  }

  @override
  bool shouldRepaint(_) => false;
}

/// 풍선(말풍선) 모양 알림
class Toast extends StatelessWidget {
  final String text;
  const Toast(this.text, {super.key});
  @override
  Widget build(BuildContext context) => Column(mainAxisSize: MainAxisSize.min, children: [
        Container(
          constraints: const BoxConstraints(maxWidth: 320),
          padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 14),
          decoration: BoxDecoration(
              color: const Color(0xFFFFFDF0),
              borderRadius: BorderRadius.circular(24),
              border: Border.all(color: const Color(0xFFD5C1EF)),
              boxShadow: [BoxShadow(color: const Color(0xFF493664).withOpacity(0.18), blurRadius: 26, offset: const Offset(0, 10))]),
          child: Text(text, textAlign: TextAlign.center, style: noto(13, w: FontWeight.w700, color: const Color(0xFF523377))),
        ),
        CustomPaint(size: const Size(18, 10), painter: BubbleTail(const Color(0xFFFFFDF0), const Color(0xFFD5C1EF))),
      ]);
}

/// 하단 탭
class BottomNav extends StatelessWidget {
  final String screen;
  final void Function(String) go;
  const BottomNav(this.screen, this.go, {super.key});
  @override
  Widget build(BuildContext context) {
    const items = [
      ['groupList', '모임창', 'users'],
      ['home', '홈', 'home'],
      ['archive', '보관함', 'book'],
    ];
    return Container(
      height: 72,
      padding: const EdgeInsets.symmetric(horizontal: 30, vertical: 7),
      decoration: BoxDecoration(
          color: Colors.white.withOpacity(0.94),
          borderRadius: BorderRadius.circular(25),
          border: Border.all(color: Colors.white.withOpacity(0.9)),
          boxShadow: [
            BoxShadow(
                color: const Color(0xFF55417A).withOpacity(0.15),
                blurRadius: 30,
                offset: const Offset(0, 12))
          ]),
      child: Row(mainAxisAlignment: MainAxisAlignment.spaceAround, children: [
        for (final it in items)
          GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: () => go(it[0]),
            child: Container(
              width: 72,
              decoration: BoxDecoration(
                  color: screen == it[0] ? C.lavender : Colors.transparent,
                  borderRadius: BorderRadius.circular(17)),
              child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                Ico(it[2],
                    color: screen == it[0] ? C.purpleDark : const Color(0xFF99939E),
                    fill: screen == it[0] ? C.lavender : Colors.transparent),
                const SizedBox(height: 3),
                Text(it[1],
                    style: noto(11,
                        w: FontWeight.w600,
                        color: screen == it[0] ? C.purpleDark : const Color(0xFF99939E))),
              ]),
            ),
          )
      ]),
    );
  }
}

/// 모달 (하단 시트형 말풍선)
class EpisoModal extends StatelessWidget {
  final String title, body;
  final VoidCallback cancel, confirm;
  final String? confirmLabel;
  final bool danger, mascot;
  const EpisoModal(
      {super.key,
      required this.title,
      required this.body,
      required this.cancel,
      required this.confirm,
      this.confirmLabel,
      this.danger = false,
      this.mascot = false});
  @override
  Widget build(BuildContext context) {
    final bg = mascot ? const Color(0xFFFFFDF0) : const Color(0xFFFFFBEA);
    final border = mascot ? Colors.transparent : const Color(0xFFD5C1EF);
    return GestureDetector(
      onTap: cancel,
      child: Container(
        color: const Color(0x88241C2B),
        padding: const EdgeInsets.all(14),
        alignment: Alignment.bottomCenter,
        child: GestureDetector(
          onTap: () {},
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 402),
            child: Padding(
              padding: EdgeInsets.only(top: mascot ? 8 : 0, bottom: 15),
              child: Stack(clipBehavior: Clip.none, children: [
                if (!mascot)
                  Positioned(
                      right: 42,
                      bottom: -15,
                      child: Transform.rotate(
                          angle: 0.7853981,
                          child: Container(
                              width: 29,
                              height: 29,
                              decoration: BoxDecoration(
                                  color: bg,
                                  border: Border(
                                      right: BorderSide(color: border),
                                      bottom: BorderSide(color: border)),
                                  borderRadius: const BorderRadius.only(
                                      bottomRight: Radius.circular(6)))))),
                if (mascot)
                  Positioned(
                      left: 58,
                      top: -10,
                      child: Transform.rotate(
                          angle: 0.7853981,
                          child: Container(width: 24, height: 24, color: bg))),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.fromLTRB(24, 28, 24, 30),
                  decoration: BoxDecoration(
                      color: bg,
                      borderRadius: BorderRadius.circular(28),
                      border: mascot ? null : Border.all(color: border),
                      boxShadow: [
                        BoxShadow(
                            color: const Color(0xFF2A1E3A).withOpacity(0.22),
                            blurRadius: 50,
                            offset: const Offset(0, 20))
                      ]),
                  child: Column(mainAxisSize: MainAxisSize.min, children: [
                    if (!mascot)
                      Container(
                        width: 52,
                        height: 52,
                        margin: const EdgeInsets.only(bottom: 14),
                        decoration: BoxDecoration(
                            color: C.purple,
                            shape: BoxShape.circle,
                            border: Border.all(color: Colors.white, width: 4)),
                        child: Center(
                            child: Ico(danger ? 'trash' : 'mic', color: C.purpleDark)),
                      ),
                    if (mascot) const SizedBox(height: 0),
                    Text(title, style: noto(18, w: FontWeight.w700)),
                    const SizedBox(height: 8),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 12),
                      child: Text(body,
                          textAlign: TextAlign.center,
                          style: noto(11, color: C.muted, height: 1.6)),
                    ),
                    const SizedBox(height: 22),
                    Row(children: [
                      Expanded(
                          flex: 10,
                          child: Btn('취소',
                              kind: BtnKind.secondary,
                              onTap: cancel,
                              bg: mascot ? const Color(0xFFFFF2A8) : null,
                              fg: mascot ? const Color(0xFF594C28) : null,
                              border: mascot ? const Color(0xFFEBD878) : null)),
                      const SizedBox(width: 8),
                      Expanded(
                          flex: 13,
                          child: Btn(confirmLabel ?? (danger ? '삭제하기' : '녹음 종료'),
                              kind: danger ? BtnKind.danger : BtnKind.primary,
                              onTap: confirm)),
                    ]),
                  ]),
                ),
                if (mascot)
                  Positioned(
                      top: -104,
                      left: 1,
                      child: Transform.scale(
                          scale: 1.2,
                          alignment: Alignment.center,
                          child: Image.asset(asset('generation-loading/star-character.png'),
                              width: 128, height: 94, fit: BoxFit.contain))),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}

/// 공통 Eyebrow
Widget eyebrow(String t) => Padding(
    padding: const EdgeInsets.only(bottom: 10),
    child: Text(t, style: noto(12, w: FontWeight.w800, color: C.purpleDark, ls: 0.96)));

/// 공통 intro copy
Widget introCopy(String eyebrowText, String h, String p, {bool compact = false}) =>
    Padding(
      padding: EdgeInsets.only(top: compact ? 25 : 28, bottom: 25),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        eyebrow(eyebrowText),
        Text(h, style: noto(29, w: FontWeight.w700, height: 1.32, ls: -1.16)),
        const SizedBox(height: 12),
        Text(p, style: noto(14, color: C.muted, height: 1.65)),
      ]),
    );

/// 한 번 탭 가능한 박스
class Tap extends StatelessWidget {
  final Widget child;
  final VoidCallback? onTap;
  const Tap({super.key, required this.child, this.onTap});
  @override
  Widget build(BuildContext context) =>
      GestureDetector(behavior: HitTestBehavior.opaque, onTap: onTap, child: child);
}
