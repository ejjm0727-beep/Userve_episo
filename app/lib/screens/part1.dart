import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../data.dart';
import '../data/account_api.dart';
import '../data/api_client.dart';
import '../data/social_api.dart';
import '../icons.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets.dart';
import '../dialogs.dart';

/// 공통 스크롤 영역 (.screen-scroll)
class Scroll extends StatelessWidget {
  final List<Widget> children;
  final double top, bottom;
  final bool nav;
  final EdgeInsets? padding;
  final CrossAxisAlignment align;
  const Scroll(this.children,
      {super.key, this.top = 0, this.bottom = 32, this.nav = false, this.padding, this.align = CrossAxisAlignment.stretch});
  @override
  Widget build(BuildContext context) => SingleChildScrollView(
        padding: padding ?? EdgeInsets.fromLTRB(22, top, 22, bottom + (nav ? 94 : 0)),
        child: Column(crossAxisAlignment: align, children: children),
      );
}

/// 갤러리에서 사진 한 장. 서버 업로드(JPG·PNG·WEBP, 10MB 이하)를 위해 JPEG 로 줄여서 받는다(아이폰 HEIC 방지).
Future<XFile?> pickImageFile() =>
    ImagePicker().pickImage(source: ImageSource.gallery, imageQuality: 85, maxWidth: 1280, maxHeight: 1280);

Future<ImageProvider?> pickImage() async {
  final x = await pickImageFile();
  if (x == null) return null;
  return FileImage(File(x.path));
}

/// 내 프로필 사진 바꾸기: 동의 확인 → 고르기 → (서버가 있으면) 업로드 → 화면에 반영.
/// 업로드에 실패하면 서버가 준 문구를 알림으로 띄우고 사진은 바꾸지 않는다.
Future<void> changeProfilePhoto(BuildContext context, AppState s) async {
  if (!await ensureConsent(context, s, 'photo')) return;
  final x = await pickImageFile();
  if (x == null) return;
  if (ApiClient.instance.enabled) {
    try {
      await AccountApi.uploadPhoto(x.path);
    } on ApiException catch (e) {
      s.showToast(e.message);
      return;
    }
  }
  s.update(() {
    s.profilePhoto = FileImage(File(x.path));
    s.profilePhotoPath = x.path;
  });
}

// ───────────────── splash
class SplashScreen extends StatefulWidget {
  const SplashScreen({super.key});
  @override
  State<SplashScreen> createState() => _SplashState();
}

class _SplashState extends State<SplashScreen> with TickerProviderStateMixin {
  late final AnimationController logo =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 850))..forward();
  late final AnimationController word =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 1150))..forward();
  late final AnimationController dots =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 1200))..repeat();
  @override
  void dispose() {
    logo.dispose();
    word.dispose();
    dots.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      height: double.infinity,
      color: C.backgroundStrong,
      child: Stack(alignment: Alignment.center, fit: StackFit.expand, children: [
        Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.center, children: [
          ScaleTransition(
            scale: Tween(begin: 0.85, end: 1.0)
                .animate(CurvedAnimation(parent: logo, curve: Curves.easeOutBack)),
            child: FadeTransition(
              opacity: logo,
              child: SizedBox(
                  width: 225,
                  height: 116,
                  child: Center(child: brandLogo(width: 205, height: 108))),
            ),
          ),
          const SizedBox(height: 12),
          AnimatedBuilder(
            animation: word,
            builder: (_, __) {
              final v = Curves.easeOut.transform(((word.value - 0.39) / 0.61).clamp(0.0, 1.0));
              return Opacity(
                  opacity: v,
                  child: Transform.translate(
                      offset: Offset(0, (1 - v) * 10),
                      child: Text('우리의 대화가, 오래 남을 이야기로',
                          style: noto(13, color: C.purpleDark))));
            },
          ),
        ]),
        Positioned(
          bottom: 44,
          left: 0,
          right: 0,
          child: Center(child: AnimatedBuilder(
            animation: dots,
            builder: (_, __) => Row(children: [
              for (var i = 0; i < 3; i++)
                Padding(
                  padding: EdgeInsets.only(left: i == 0 ? 0 : 6),
                  child: Opacity(
                    opacity: (0.35 +
                            0.65 *
                                (1 - ((dots.value - i * 0.125) % 1.0 - 0.3).abs().clamp(0.0, 1.0)))
                        .clamp(0.3, 1.0),
                    child: Container(
                        width: 5,
                        height: 5,
                        decoration: BoxDecoration(
                            color: C.purpleDark, borderRadius: BorderRadius.circular(5))),
                  ),
                )
            ], mainAxisSize: MainAxisSize.min),
          )),
        ),
      ]),
    );
  }
}

// ───────────────── profile
class ProfileScreen extends StatefulWidget {
  const ProfileScreen({super.key});
  @override
  State<ProfileScreen> createState() => _ProfileState();
}

class _ProfileState extends State<ProfileScreen> {
  late final TextEditingController ctrl;
  bool busy = false;
  @override
  void initState() {
    super.initState();
    ctrl = TextEditingController();
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    if (ctrl.text != s.name) ctrl.text = s.name;
    // 사진 AI 참고 동의는 약관 화면에서 이미 받았다 (photo_ai, 필수)
    final ok = s.profilePhoto != null && s.name.trim().isNotEmpty && !busy;
    return Column(children: [
      const Header('프로필 만들기', transparent: true),
      Expanded(
        child: Scroll(top: 12, [
          const StepBar(1, 1, pill: false),
          Padding(
            padding: const EdgeInsets.only(top: 28, bottom: 25),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              eyebrow('처음 만났네요'),
              Text('웹툰 속 나를\n알려주세요',
                  style: noto(29, w: FontWeight.w700, height: 1.32, ls: -1.16)),
              const SizedBox(height: 12),
              Text('친구들이 알아볼 수 있는 이름과 사진이면 충분해요.',
                  style: noto(14, color: C.muted, height: 1.65)),
            ]),
          ),
          Center(
            child: Tap(
              onTap: () => changeProfilePhoto(context, s),
              child: SizedBox(
                width: 108,
                height: 108,
                child: Stack(clipBehavior: Clip.none, children: [
                  Positioned.fill(child: Container(
                    decoration: BoxDecoration(
                        color: C.lavender,
                        borderRadius: BorderRadius.circular(43),
                        boxShadow: [BoxShadow(color: const Color(0xFF674C9E).withOpacity(0.12), blurRadius: 18, offset: const Offset(0, 9))],
                        image: s.profilePhoto != null
                            ? DecorationImage(image: s.profilePhoto!, fit: BoxFit.cover)
                            : null),
                    child: s.profilePhoto != null
                        ? null
                        : Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                            const Ico('camera', size: 27, color: C.purpleDark),
                            const SizedBox(height: 5),
                            Text('사진 선택', style: noto(12, w: FontWeight.w700, color: C.purpleDark)),
                          ]),
                  )),
                  if (s.profilePhoto == null)
                    const Positioned.fill(child: IgnorePointer(child: CustomPaint(painter: _DashedBox()))),
                  Positioned(
                    right: -2,
                    bottom: 3,
                    child: Container(
                      width: 29,
                      height: 29,
                      decoration: BoxDecoration(
                          color: C.purple,
                          shape: BoxShape.circle,
                          border: Border.all(color: Colors.white, width: 3)),
                      child: const Center(child: Ico('plus', size: 16, color: Colors.white)),
                    ),
                  ),
                ]),
              ),
            ),
          ),
          const SizedBox(height: 26),
          FieldLabel('이름 또는 닉네임',
              controller: ctrl,
              hint: '예: 정하은',
              maxLength: 12,
              onChanged: (v) => s.update(() => s.name = v)),
          SpeechCard(
            padding: const EdgeInsets.fromLTRB(20, 19, 17, 18),
            child: Row(children: [
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('사진은 이렇게 사용해요',
                      style: noto(13, w: FontWeight.w700, color: const Color(0xFF7253A6), height: 1.4)),
                  const SizedBox(height: 5),
                  Text('웹툰을 만들 때 나다운 인물로 표현하기 위한 AI 참고 이미지로만 사용돼요.',
                      style: noto(11, color: const Color(0xFF7253A6), height: 1.6)),
                ]),
              ),
            ]),
          ),
          const SizedBox(height: 24),
          Btn('EPISO 시작하기',
              onTap: ok
                  ? () async {
                      setState(() => busy = true);
                      try {
                        if (ApiClient.instance.enabled) await AccountApi.saveName(s.name.trim());
                        await s.saveProfile();
                        s.go('home');
                      } on ApiException catch (e) {
                        s.showToast(e.message);
                      } finally {
                        if (mounted) setState(() => busy = false);
                      }
                    }
                  : null),
        ]),
      ),
    ]);
  }
}

class _DashedBox extends CustomPainter {
  const _DashedBox();
  @override
  void paint(Canvas c, Size s) {
    final p = Paint()
      ..color = const Color(0xFFA98FD3)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5;
    final path = Path()..addRRect(RRect.fromRectAndRadius(Offset.zero & s, const Radius.circular(43)));
    for (final m in path.computeMetrics()) {
      for (var d = 0.0; d < m.length; d += 9) {
        c.drawPath(m.extractPath(d, d + 5), p);
      }
    }
  }

  @override
  bool shouldRepaint(_) => false;
}

/// .field-label + input
class FieldLabel extends StatelessWidget {
  final String label, hint;
  final TextEditingController? controller;
  final int? maxLength;
  final ValueChanged<String>? onChanged;
  final int maxLines;
  final double? height;
  const FieldLabel(this.label,
      {super.key, this.controller, this.hint = '', this.maxLength, this.onChanged, this.maxLines = 1, this.height});
  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 20),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(label, style: noto(13, w: FontWeight.w700, color: const Color(0xFF4C3C5A))),
        const SizedBox(height: 9),
        SizedBox(
          height: height,
          child: TextField(
            controller: controller,
            maxLength: maxLength,
            maxLines: maxLines,
            onChanged: onChanged,
            style: noto(14),
            cursorColor: C.purple,
            decoration: InputDecoration(
              counterText: '',
              hintText: hint,
              hintStyle: noto(14, color: const Color(0xFFACA6B0)),
              filled: true,
              fillColor: Colors.white,
              contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 15),
              enabledBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(14),
                  borderSide: const BorderSide(color: Color(0xFFDED8E4))),
              focusedBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(14),
                  borderSide: const BorderSide(color: C.purple)),
            ),
          ),
        ),
      ]),
    );
  }
}

// ───────────────── home
Widget groupCard(BuildContext context, GroupSummary g, {bool pinned = false}) {
  final s = AppScope.of(context);
  return Container(
    constraints: const BoxConstraints(minHeight: 78),
    padding: const EdgeInsets.fromLTRB(13, 12, 13, 12),
    decoration: _listCard(pinned ? const Color(0xFFFFF7C9) : Colors.white.withOpacity(0.94)),
    child: Row(children: [
      Tap(
        onTap: () async {
          final p = await pickImageWithConsent(context, s);
          if (p != null) {
            s.update(() => s.groupImages[g.id] = p);
            s.showToast('모임 이미지를 변경했어요');
          }
        },
        child: SizedBox(
          width: 52,
          height: 52,
          child: Stack(clipBehavior: Clip.none, children: [
            Container(
              width: 52,
              height: 52,
              clipBehavior: Clip.antiAlias,
              decoration: BoxDecoration(color: g.accent, borderRadius: BorderRadius.circular(18)),
              child: s.groupImages[g.id] != null
                  ? Image(image: s.groupImages[g.id]!, fit: BoxFit.cover)
                  : Center(child: Ico(g.icon, size: 22, color: const Color(0xFF7253A6))),
            ),
            Positioned(
              right: -4,
              bottom: -4,
              child: Container(
                width: 20,
                height: 20,
                decoration: BoxDecoration(
                    color: const Color(0xFFA88ADB),
                    shape: BoxShape.circle,
                    border: Border.all(color: Colors.white, width: 2),
                    boxShadow: [
                      BoxShadow(
                          color: const Color(0xFF533A77).withOpacity(0.18),
                          blurRadius: 7,
                          offset: const Offset(0, 3))
                    ]),
                child: const Center(child: Ico('camera', size: 10, color: Colors.white)),
              ),
            ),
          ]),
        ),
      ),
      const SizedBox(width: 14),
      Expanded(
        child: Tap(
          onTap: () => s.openGroup(g.id),
          child: SizedBox(
            width: double.infinity,
            height: 52,
            child: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Flexible(
                    child: Text(g.name,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: noto(14, w: FontWeight.w800, color: const Color(0xFF443457), height: 1.4))),
                if (pinned) ...[const SizedBox(width: 5), const Ico('pin', size: 15, color: Color(0xFF6F6580))],
              ]),
              const SizedBox(height: 5),
              Text('멤버 ${g.members + (s.extraMembers[g.id]?.length ?? 0)}명', style: noto(10, color: const Color(0xFF81788C))),
            ]),
          ),
        ),
      ),
    ]),
  );
}

Widget sectionTitle(String t, {String? count, Widget? leading, Widget? trailing, double top = 27}) =>
    Padding(
      padding: EdgeInsets.only(top: top, bottom: 14),
      child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
        Row(children: [
          if (leading != null) ...[leading, const SizedBox(width: 7)],
          Text(t, style: noto(16, w: FontWeight.w800)),
          if (count != null) ...[
            const SizedBox(width: 7),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
              decoration: BoxDecoration(color: C.lavender, borderRadius: BorderRadius.circular(10)),
              child: Text(count, style: dm(12, color: C.purpleDark)),
            ),
          ],
        ]),
        if (trailing != null) trailing,
      ]),
    );

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final top = topInset(context);
    return LayoutBuilder(builder: (context, box) {
      // 아래 카드 2장 + 탭바 자리를 남기고 하늘 배경이 화면을 채운다.
      final hero = (box.maxHeight - 294).clamp(360.0, 640.0);
      return SingleChildScrollView(
        padding: const EdgeInsets.only(bottom: 114),
        child: Column(children: [
          Container(
            height: hero,
            width: double.infinity,
            padding: EdgeInsets.fromLTRB(22, 28 + (top - 44), 22, 42),
            decoration: const BoxDecoration(
              color: Color(0xFFDCE8FF),
              borderRadius: BorderRadius.vertical(bottom: Radius.circular(34)),
              image: DecorationImage(
                  image: AssetImage('assets/images/episo-home-hero-clean.png'),
                  fit: BoxFit.cover,
                  alignment: Alignment(0, 0.16)),
            ),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                ColorFiltered(
                  colorFilter: const ColorFilter.mode(Colors.white, BlendMode.srcIn),
                  child: brandLogo(width: 102),
                ),
                Row(children: [
                  Builder(builder: (bc) => _homeTool(
                      onTap: () => showNoNotice(bc),
                      child: const Ico('bell', color: C.purpleDark))),
                  const SizedBox(width: 9),
                  Builder(builder: (bc) => _homeTool(
                      onTap: () => showProfileBubble(bc, s, () => changeProfilePhoto(bc, s)),
                      child: Avatar(s.displayName, image: s.profilePhoto, size: 38, border: false))),
                ]),
              ]),
              const SizedBox(height: 86),
              Text('${s.displayName}님, 오늘도', style: jalnan(13, color: const Color(0xFF5E4790))),
              const SizedBox(height: 7),
              Text('우리의 이야기를\n웹툰으로 담아볼까요?',
                  style: jalnan(26,
                      color: const Color(0xFF543D87),
                      height: 1.42,
                      ls: -1.17,
                      shadows: const [Shadow(color: Color(0xBFFFFFFF), offset: Offset(0, 1))])),
            ]),
          ),
          Transform.translate(
            offset: const Offset(0, -64),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 22),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                _homeCard(
                    onTap: () => s.go('recordGroup'),
                    height: 116,
                    colors: const [Color(0xFFCBB6F6), Color(0xFF9C7DDD)],
                    tile: Colors.white.withOpacity(0.22),
                    icon: 'mic',
                    title: '대화 녹음하기',
                    sub: '함께한 순간을 기록해요',
                    titleColor: Colors.white,
                    subColor: Colors.white.withOpacity(0.78),
                    arrowBg: const Color(0xFFFFF2A8),
                    arrow: const Color(0xFF5D477D)),
                const SizedBox(height: 14),
                _homeCard(
                    onTap: () async {
                      if (await ensureConsent(context, s, 'camera')) s.go('qrScan');
                    },
                    height: 112,
                    colors: const [Color(0xFFFFF9CC), Color(0xFFFFF7C2)],
                    tile: const Color(0xFFA88ADB),
                    icon: 'scan',
                    title: 'QR로 모임 참여',
                    sub: '친구의 QR 코드를 스캔해 참여해요',
                    titleColor: const Color(0xFF2D2640),
                    subColor: C.muted,
                    arrowBg: const Color(0xFFA88ADB),
                    arrow: Colors.white),
              ]),
            ),
          ),
        ]),
      );
    });
  }

  Widget _homeCard(
          {required VoidCallback onTap,
          required double height,
          required List<Color> colors,
          required Color tile,
          required String icon,
          required String title,
          required String sub,
          required Color titleColor,
          required Color subColor,
          required Color arrowBg,
          required Color arrow}) =>
      Tap(
        onTap: onTap,
        child: Container(
          height: height,
          padding: const EdgeInsets.symmetric(horizontal: 18),
          decoration: BoxDecoration(
              gradient: LinearGradient(begin: const Alignment(-0.8, -1), end: const Alignment(0.8, 1), colors: colors),
              borderRadius: BorderRadius.circular(26),
              border: Border.all(color: Colors.white.withOpacity(0.86)),
              boxShadow: [BoxShadow(color: const Color(0xFF674C9E).withOpacity(0.18), blurRadius: 30, offset: const Offset(0, 15))]),
          child: Row(children: [
            Container(
              width: 60,
              height: 60,
              decoration: BoxDecoration(
                  color: tile, borderRadius: BorderRadius.circular(20), border: Border.all(color: Colors.white.withOpacity(0.55))),
              child: Center(child: Ico(icon, size: 36, color: Colors.white)),
            ),
            const SizedBox(width: 14),
            Expanded(
                child: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(title, style: jalnan(19, color: titleColor, ls: -0.66)),
              const SizedBox(height: 6),
              Text(sub, style: noto(11, color: subColor)),
            ])),
            Container(
                width: 38,
                height: 38,
                decoration: BoxDecoration(color: arrowBg, shape: BoxShape.circle),
                child: Center(child: Ico('chevron', color: arrow))),
          ]),
        ),
      );

  Widget _homeTool({required Widget child, VoidCallback? onTap}) => Tap(
        onTap: onTap,
        child: Container(
          width: 44,
          height: 44,
          decoration: BoxDecoration(
              color: Colors.white.withOpacity(0.8),
              borderRadius: BorderRadius.circular(15),
              border: Border.all(color: Colors.white.withOpacity(0.85)),
              boxShadow: [
                BoxShadow(
                    color: const Color(0xFF503D78).withOpacity(0.12),
                    blurRadius: 16,
                    offset: const Offset(0, 6))
              ]),
          child: Center(child: child),
        ),
      );
}

// ───────────────── 모임 (하단 탭 '모임창')
class GroupListScreen extends StatefulWidget {
  const GroupListScreen({super.key});
  @override
  State<GroupListScreen> createState() => _GroupListState();
}

class _GroupListState extends State<GroupListScreen> {
  String q = '';

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final k = q.trim().toLowerCase();
    final list = s.homeGroups.where((g) => k.isEmpty || g.name.toLowerCase().contains(k)).toList();
    final pinned = list.where((g) => g.id == 'mangwon').toList();
    final others = list.where((g) => g.id != 'mangwon').toList();
    return Column(children: [
      Header('모임',
          transparent: true,
          right: Builder(builder: (bc) => IconBtn('bell', color: const Color(0xFF654991), onTap: () => showNoNotice(bc)))),
      Expanded(
        child: Scroll(top: 4, nav: true, bottom: 25, [
          SearchField(hint: '모임 이름 검색', onChanged: (v) => setState(() => q = v)),
          const SizedBox(height: 14),
          Tap(
            onTap: () => s.go('friends'),
            child: Container(
              height: 72,
              padding: const EdgeInsets.symmetric(horizontal: 14),
              decoration: _listCard(Colors.white.withOpacity(0.92)),
              child: Row(children: [
                Container(
                    width: 46,
                    height: 46,
                    decoration: BoxDecoration(color: const Color(0xFFF1EAFF), borderRadius: BorderRadius.circular(14)),
                    child: const Center(child: Ico('userPlus', size: 25, color: Color(0xFF7253A6)))),
                const SizedBox(width: 16),
                Expanded(
                    child: Text.rich(TextSpan(children: [
                  TextSpan(text: '내 친구  ', style: noto(16, w: FontWeight.w800)),
                  TextSpan(text: '${s.visibleFriends.length}명', style: noto(16, w: FontWeight.w800, color: const Color(0xFF7253A6))),
                ]))),
                Container(
                    width: 36,
                    height: 36,
                    decoration: const BoxDecoration(color: Color(0xFFF1EAFF), shape: BoxShape.circle),
                    child: const Center(child: Ico('chevron', size: 18, color: Color(0xFF7253A6)))),
              ]),
            ),
          ),
          sectionTitle('즐겨찾기',
              top: 28,
              trailing: Tap(
                onTap: () => s.openCreateGroup('groupList'),
                child: Row(children: [
                  const Ico('plus', size: 18, color: C.purpleDark),
                  const SizedBox(width: 3),
                  Text('새 모임', style: noto(12, w: FontWeight.w700, color: C.purpleDark)),
                ]),
              )),
          for (final g in pinned) groupCard(context, g, pinned: true),
          if (pinned.isNotEmpty) const SizedBox(height: 20),
          for (final g in others) Padding(padding: const EdgeInsets.only(bottom: 12), child: groupCard(context, g)),
          if (list.isEmpty)
            Padding(
                padding: const EdgeInsets.symmetric(vertical: 50),
                child: Center(child: Text('검색 결과가 없어요', style: noto(14, w: FontWeight.w700, color: C.muted)))),
        ]),
      ),
    ]);
  }
}

// ───────────────── 대화 녹음하기 → 모임 선택
class RecordGroupScreen extends StatefulWidget {
  const RecordGroupScreen({super.key});
  @override
  State<RecordGroupScreen> createState() => _RecordGroupState();
}

class _RecordGroupState extends State<RecordGroupScreen> {
  String q = '';

  Widget _pick(AppState s, GroupSummary g, {bool pinned = false}) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Tap(
          onTap: () {
            s.selectedGroupId = g.id;
            s.groupReturnScreen = 'home';
            s.go('participants');
          },
          child: Container(
            constraints: const BoxConstraints(minHeight: 78),
            padding: const EdgeInsets.fromLTRB(13, 12, 14, 12),
            decoration: _listCard(pinned ? const Color(0xFFFFF7C9) : Colors.white.withOpacity(0.94)),
            child: Row(children: [
              Container(
                width: 52,
                height: 52,
                clipBehavior: Clip.antiAlias,
                decoration: BoxDecoration(color: g.accent, borderRadius: BorderRadius.circular(18)),
                child: s.groupImages[g.id] != null
                    ? Image(image: s.groupImages[g.id]!, fit: BoxFit.cover)
                    : Center(child: Ico(g.icon, size: 22, color: const Color(0xFF7253A6))),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Flexible(
                        child: Text(g.name,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: noto(14, w: FontWeight.w800, color: const Color(0xFF443457), height: 1.4))),
                    if (pinned) ...[const SizedBox(width: 5), const Ico('pin', size: 15, color: Color(0xFF6F6580))],
                  ]),
                  const SizedBox(height: 5),
                  Text('멤버 ${g.members + (s.extraMembers[g.id]?.length ?? 0)}명', style: noto(10, color: const Color(0xFF81788C))),
                ]),
              ),
              Container(
                  width: 36,
                  height: 36,
                  decoration: const BoxDecoration(color: Color(0xFFF1EAFF), shape: BoxShape.circle),
                  child: const Center(child: Ico('chevron', size: 18, color: Color(0xFF7253A6)))),
            ]),
          ),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final k = q.trim().toLowerCase();
    final list = s.homeGroups.where((g) => k.isEmpty || g.name.toLowerCase().contains(k)).toList();
    final pinned = list.where((g) => g.id == 'mangwon').toList();
    final others = list.where((g) => g.id != 'mangwon').toList();
    return Column(children: [
      Header('모임 선택', transparent: true, onBack: () => s.go('home')),
      Expanded(
        child: Scroll(top: 4, bottom: 30, [
          introCopy('대화 녹음하기', '어느 모임의\n대화인가요?', '녹음을 시작할 모임을 선택해 주세요.', compact: true),
          SearchField(hint: '모임 이름 검색', onChanged: (v) => setState(() => q = v)),
          sectionTitle('내 모임',
              top: 24,
              trailing: Tap(
                onTap: () => s.openCreateGroup('recordGroup'),
                child: Row(children: [
                  const Ico('plus', size: 18, color: C.purpleDark),
                  const SizedBox(width: 3),
                  Text('새 모임', style: noto(12, w: FontWeight.w700, color: C.purpleDark)),
                ]),
              )),
          for (final g in pinned) _pick(s, g, pinned: true),
          for (final g in others) _pick(s, g),
          if (list.isEmpty)
            Padding(
                padding: const EdgeInsets.symmetric(vertical: 50),
                child: Center(child: Text('검색 결과가 없어요', style: noto(14, w: FontWeight.w700, color: C.muted)))),
        ]),
      ),
    ]);
  }
}

BoxDecoration _listCard(Color bg) => BoxDecoration(
    color: bg,
    borderRadius: BorderRadius.circular(22),
    border: Border.all(color: const Color(0xFFE5DAF7)),
    boxShadow: [BoxShadow(color: const Color(0xFF674C9E).withOpacity(0.09), blurRadius: 22, offset: const Offset(0, 9))]);

/// 둥근 검색창 (모임·친구·보관함 공용)
class SearchField extends StatelessWidget {
  final String hint;
  final TextEditingController? controller;
  final ValueChanged<String> onChanged;
  final VoidCallback? onClear;
  final bool autofocus;
  const SearchField({super.key, required this.hint, required this.onChanged, this.controller, this.onClear, this.autofocus = false});
  @override
  Widget build(BuildContext context) => Container(
        height: 54,
        padding: const EdgeInsets.symmetric(horizontal: 16),
        decoration: BoxDecoration(
            color: Colors.white.withOpacity(0.82),
            borderRadius: BorderRadius.circular(20),
            border: Border.all(color: const Color(0xFFDED2EE)),
            boxShadow: [BoxShadow(color: const Color(0xFF543E74).withOpacity(0.06), blurRadius: 18, offset: const Offset(0, 8))]),
        child: Row(children: [
          const Ico('search', size: 20, color: Color(0xFF948E99)),
          const SizedBox(width: 10),
          Expanded(
            child: TextField(
              controller: controller,
              autofocus: autofocus,
              onChanged: onChanged,
              style: noto(13),
              decoration: InputDecoration(
                  border: InputBorder.none, isDense: true, hintText: hint, hintStyle: noto(13, color: const Color(0xFFB4AEBA))),
            ),
          ),
          if (onClear != null)
            Tap(onTap: onClear, child: const Padding(padding: EdgeInsets.all(3), child: Ico('close', size: 17, color: Color(0xFF999999)))),
        ]),
      );
}

// ───────────────── friends
class FriendsScreen extends StatefulWidget {
  const FriendsScreen({super.key});
  @override
  State<FriendsScreen> createState() => _FriendsState();
}

class _FriendsState extends State<FriendsScreen> {
  final ctrl = TextEditingController();
  Widget personRow(String name, String handle, Color color, Widget trailing, {String? photoUrl}) => Container(
        constraints: const BoxConstraints(minHeight: 70),
        margin: const EdgeInsets.only(bottom: 9),
        padding: const EdgeInsets.fromLTRB(11, 9, 11, 9),
        decoration: BoxDecoration(
            color: Colors.white.withOpacity(0.72),
            borderRadius: BorderRadius.circular(20),
            border: Border.all(color: const Color(0xFFE0D5EF).withOpacity(0.8)),
            boxShadow: [
              BoxShadow(
                  color: const Color(0xFF543E73).withOpacity(0.05),
                  blurRadius: 17,
                  offset: const Offset(0, 7))
            ]),
        child: Row(children: [
          Avatar(name, color: color, photoUrl: photoUrl),
          const SizedBox(width: 12),
          Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(name, style: noto(14, w: FontWeight.w700)),
            Text(handle, style: noto(11, color: C.muted)),
          ])),
          trailing,
        ]),
      );

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final q = s.friendQuery;
    return Column(children: [
      Header('내 친구',
          transparent: true,
          onBack: () => s.go('groupList'),
          right: Builder(builder: (bc) => IconBtn('bell', color: const Color(0xFF654991), onTap: () => showNoNotice(bc)))),
      Expanded(
        child: Scroll(top: 4, bottom: 30, [
          SearchField(
              hint: '친구 이름 검색',
              controller: ctrl,
              onChanged: (v) {
                s.update(() => s.friendQuery = v);
                s.searchHandle(v);
              },
              onClear: q.isEmpty
                  ? null
                  : () {
                      ctrl.clear();
                      s.update(() => s.friendQuery = '');
                    }),
          if (s.online)
            ..._online(s, q)
          else if (q.isNotEmpty) ...[
            sectionTitle('검색 결과', count: '${_matches(s, q).length}'),
            if (_matches(s, q).isEmpty)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 60, horizontal: 20),
                child: Column(children: [
                  Container(
                    width: 72,
                    height: 72,
                    margin: const EdgeInsets.only(bottom: 18),
                    decoration: const BoxDecoration(
                        color: C.lavender,
                        borderRadius: BorderRadius.only(
                            topLeft: Radius.circular(32),
                            topRight: Radius.circular(40),
                            bottomRight: Radius.circular(36),
                            bottomLeft: Radius.circular(32))),
                    child: const Center(child: Ico('search', color: C.purpleDark)),
                  ),
                  Text('검색 결과가 없어요', style: noto(16, w: FontWeight.w700)),
                  const SizedBox(height: 8),
                  Text('아이디나 닉네임을 다시 확인해 주세요.', style: noto(12, color: C.muted)),
                ]),
              )
            else
              for (final f in _matches(s, q))
              f.id != 'yuna'
                  ? personRow(s.nick(f), f.handle, f.color, Row(children: [
                      const Ico('check', size: 14, color: C.green),
                      const SizedBox(width: 3),
                      Text('친구', style: noto(11, w: FontWeight.w700, color: C.green)),
                    ]))
                  : personRow(
                  '최유나',
                  '@yunarchive',
                  const Color(0xFFFFF9C7),
                  s.requestState == 'none'
                      ? _small('친구 요청', false, () => s.update(() => s.requestState = 'sent'))
                      : s.requestState == 'sent'
                          ? _small('요청 보냄', true, () => s.showToast('상대방의 수락을 기다리고 있어요'))
                          : Row(children: [
                              const Ico('check', size: 14, color: C.green),
                              const SizedBox(width: 3),
                              Text('친구', style: noto(11, w: FontWeight.w700, color: C.green)),
                            ])),
            if (s.requestState == 'sent' && _matches(s, q).any((f) => f.id == 'yuna'))
              Padding(
                padding: const EdgeInsets.only(top: 15),
                child: SpeechCard(
                  bg: const Color(0xFFFAF7FF),
                  border: C.purple,
                  radius: 14,
                  tailRight: 30,
                  padding: const EdgeInsets.fromLTRB(13, 12, 13, 12),
                  child: Row(children: [
                    const Ico('spark', size: 17, color: C.purpleDark),
                    const SizedBox(width: 9),
                    Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text('프로토타입 데모', style: noto(10, w: FontWeight.w700, color: C.purpleDark)),
                      Text('상대방의 수락을 시뮬레이션할 수 있어요.', style: noto(10, color: C.muted)),
                    ])),
                    const SizedBox(width: 9),
                    Tap(
                      onTap: () => s.update(() => s.requestState = 'friend'),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 7),
                        decoration: BoxDecoration(color: C.purple, borderRadius: BorderRadius.circular(9)),
                        child: Text('수락 받기', style: noto(10, w: FontWeight.w700, color: Colors.white)),
                      ),
                    ),
                  ]),
                ),
              ),
          ] else ...[
            if (s.incoming) ...[
              sectionTitle('받은 요청', count: '1'),
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                    color: const Color(0xFFFFF9CA).withOpacity(0.88),
                    borderRadius: BorderRadius.circular(22),
                    border: Border.all(color: const Color(0xFFEADB91)),
                    boxShadow: [
                      BoxShadow(
                          color: const Color(0xFF8B712D).withOpacity(0.08),
                          blurRadius: 25,
                          offset: const Offset(0, 11))
                    ]),
                child: Row(children: [
                  Avatar(incomingFriend.name, color: incomingFriend.color),
                  const SizedBox(width: 9),
                  Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(incomingFriend.name, style: noto(14, w: FontWeight.w700)),
                    Text(incomingFriend.handle, style: noto(11, color: C.muted)),
                  ])),
                  Tap(
                    onTap: () => s.update(() => s.incoming = false),
                    child: Container(
                        width: 34,
                        height: 34,
                        decoration: const BoxDecoration(color: Color(0xFFEBE8ED), shape: BoxShape.circle),
                        child: const Center(child: Ico('close', size: 17, color: Color(0xFF817B85)))),
                  ),
                  const SizedBox(width: 9),
                  Tap(
                    onTap: () {
                      s.update(() {
                        s.incoming = false;
                        s.acceptedIncoming = true;
                      });
                      s.showToast('오서준님과 친구가 되었어요');
                    },
                    child: Container(
                        width: 34,
                        height: 34,
                        decoration: const BoxDecoration(color: C.purple, shape: BoxShape.circle),
                        child: const Center(child: Ico('check', size: 17, color: Colors.white))),
                  ),
                ]),
              ),
            ],
            sectionTitle('내 친구', count: '${s.visibleFriends.length}'),
            for (final f in s.visibleFriends)
              personRow(s.nick(f), f.handle, f.color, IconBtn('more', color: const Color(0xFF654991), onTap: () => showFriendMenu(context, s, f))),
          ],
        ]),
      ),
    ]);
  }

  Widget _friendBadge() => Row(children: [
        const Ico('check', size: 14, color: C.green),
        const SizedBox(width: 3),
        Text('친구', style: noto(11, w: FontWeight.w700, color: C.green)),
      ]);

  /// 서버 모드: 받은 요청 / 내 친구 / 핸들 검색 결과
  List<Widget> _online(AppState s, String q) {
    final k = q.trim().toLowerCase();
    if (k.isNotEmpty) {
      final mine = s.visibleFriends
          .where((f) => f.name.toLowerCase().contains(k) || f.handle.toLowerCase().contains(k) || s.nick(f).toLowerCase().contains(k))
          .toList();
      final r = s.searchResult;
      final extra = r != null && !mine.any((f) => f.id == r.user.id) ? r : null;
      final count = mine.length + (extra == null ? 0 : 1);
      return [
        sectionTitle('검색 결과', count: '$count'),
        for (final f in mine) personRow(s.nick(f), f.handle, f.color, _friendBadge(), photoUrl: f.photoUrl),
        if (extra != null)
          personRow(
              extra.user.name,
              extra.user.handle,
              extra.user.color,
              extra.relation == 'friend'
                  ? _friendBadge()
                  : extra.relation == 'request_sent'
                      ? _small('요청 보냄', true, () => s.showToast('상대방의 수락을 기다리고 있어요'))
                      : extra.relation == 'request_received'
                          ? _small('요청 수락', false, () async {
                              final req = s.sIncoming.where((x) => x.user.id == extra.user.id).toList();
                              if (req.isEmpty) return;
                              await s.serverDo(() => SocialApi.acceptRequest(req.first.id), ok: '${extra.user.name}님과 친구가 되었어요');
                              s.searchHandle(q);
                            })
                          : _small('친구 요청', false, () async {
                              final ok = await s.serverDo(() => SocialApi.sendRequest(extra.user.id), ok: '친구 요청을 보냈어요', reload: false);
                              if (ok) s.searchHandle(q);
                            }),
              photoUrl: extra.user.photoUrl),
        if (count == 0)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 60, horizontal: 20),
            child: Column(children: [
              Text('검색 결과가 없어요', style: noto(16, w: FontWeight.w700)),
              const SizedBox(height: 8),
              Text('친구가 아닌 사람은 아이디(@핸들)를 정확히 입력하면 찾을 수 있어요.', textAlign: TextAlign.center, style: noto(12, color: C.muted)),
            ]),
          ),
      ];
    }
    return [
      if (s.sIncoming.isNotEmpty) ...[
        sectionTitle('받은 요청', count: '${s.sIncoming.length}'),
        for (final r in s.sIncoming)
          Container(
            margin: const EdgeInsets.only(bottom: 9),
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
                color: const Color(0xFFFFF9CA).withOpacity(0.88),
                borderRadius: BorderRadius.circular(22),
                border: Border.all(color: const Color(0xFFEADB91))),
            child: Row(children: [
              Avatar(r.user.name, color: r.user.color, photoUrl: r.user.photoUrl),
              const SizedBox(width: 9),
              Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(r.user.name, style: noto(14, w: FontWeight.w700)),
                Text(r.user.handle, style: noto(11, color: C.muted)),
              ])),
              Tap(
                onTap: () => s.serverDo(() => SocialApi.declineRequest(r.id)),
                child: Container(
                    width: 34,
                    height: 34,
                    decoration: const BoxDecoration(color: Color(0xFFEBE8ED), shape: BoxShape.circle),
                    child: const Center(child: Ico('close', size: 17, color: Color(0xFF817B85)))),
              ),
              const SizedBox(width: 9),
              Tap(
                onTap: () => s.serverDo(() => SocialApi.acceptRequest(r.id), ok: '${r.user.name}님과 친구가 되었어요'),
                child: Container(
                    width: 34,
                    height: 34,
                    decoration: const BoxDecoration(color: C.purple, shape: BoxShape.circle),
                    child: const Center(child: Ico('check', size: 17, color: Colors.white))),
              ),
            ]),
          ),
      ],
      sectionTitle('내 친구', count: '${s.visibleFriends.length}'),
      for (final f in s.visibleFriends)
        personRow(s.nick(f), f.handle, f.color, IconBtn('more', color: const Color(0xFF654991), onTap: () => showFriendMenu(context, s, f)), photoUrl: f.photoUrl),
    ];
  }

  List<Friend> _matches(AppState s, String q) {
    final k = q.trim().toLowerCase();
    final pool = [...s.visibleFriends, if (!s.visibleFriends.contains(yuna)) yuna];
    return pool
        .where((f) => f.name.toLowerCase().contains(k) || f.handle.toLowerCase().contains(k) || s.nick(f).toLowerCase().contains(k))
        .toList();
  }

  Widget _small(String t, bool muted, VoidCallback onTap) => Tap(
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
          decoration: BoxDecoration(
              color: muted ? const Color(0xFFF0EEF2) : const Color(0xFFEEE5FF),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: muted ? const Color(0xFFF0EEF2) : const Color(0xFFD7C4EE))),
          child: Text(t, style: noto(11, w: FontWeight.w700, color: muted ? const Color(0xFF858087) : C.purpleDark)),
        ),
      );
}

// ───────────────── archive
class BookTone {
  final Color light, frame, deep, spineText;
  const BookTone(this.light, this.frame, this.deep, this.spineText);
}

const bookTones = {
  'yellow': BookTone(Color(0xFFFFF5BF), Color(0xFFF2D778), Color(0xFFC7A84F), Color(0xB8674F1F)),
  'white': BookTone(Color(0xFFFFFFFF), Color(0xFFECEBF5), Color(0xFFBBB8CF), Color(0xB368607D)),
  'pink': BookTone(Color(0xFFFFE2F3), Color(0xFFEFAED8), Color(0xFFBF78AD), Color(0xB3703A62)),
};

/// 3D 책 오브젝트 (.book-object)
class BookObject extends StatelessWidget {
  final String cover, tone;
  final double height;
  const BookObject(this.cover, this.tone, {super.key, this.height = 198});
  @override
  Widget build(BuildContext context) {
    final t = bookTones[tone]!;
    return LayoutBuilder(builder: (context, c) {
      final w = c.maxWidth;
      final m = Matrix4.identity()
        ..setEntry(3, 2, 0.0014)
        ..rotateY(-0.1047)
        ..rotateZ(-0.0140);
      return Transform(
        alignment: Alignment.centerLeft,
        transform: m,
        child: SizedBox(
          width: w,
          height: height,
          child: Stack(clipBehavior: Clip.none, children: [
            // frame
            Positioned(
              left: 0,
              right: 0,
              top: 4,
              bottom: 1,
              child: Container(
                decoration: BoxDecoration(
                  borderRadius: const BorderRadius.only(
                      topLeft: Radius.circular(18),
                      topRight: Radius.circular(25),
                      bottomRight: Radius.circular(25),
                      bottomLeft: Radius.circular(16)),
                  border: Border.all(color: const Color(0xFF5B3E82).withOpacity(0.3)),
                  gradient: LinearGradient(
                      begin: const Alignment(-0.7, -1),
                      end: const Alignment(0.7, 1),
                      colors: [t.deep, t.light, t.frame],
                      stops: const [0, 0.48, 1]),
                  boxShadow: [
                    BoxShadow(
                        color: const Color(0xFF493167).withOpacity(0.17),
                        blurRadius: 13,
                        offset: const Offset(0, 8))
                  ],
                ),
              ),
            ),
            // pages
            Positioned(
              left: 23,
              right: 4,
              bottom: 6,
              height: 28,
              child: Container(
                decoration: BoxDecoration(
                  borderRadius: const BorderRadius.only(
                      topLeft: Radius.circular(4),
                      topRight: Radius.circular(6),
                      bottomRight: Radius.circular(18),
                      bottomLeft: Radius.circular(8)),
                  border: Border.all(color: const Color(0xFFA282B1).withOpacity(0.24)),
                  gradient: const LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      colors: [Color(0xFFFFFDF5), Color(0xFFFFF8E9), Color(0xFFEFE1D7)],
                      stops: [0, 0.52, 1]),
                  boxShadow: [
                    BoxShadow(
                        color: const Color(0xFF422D53).withOpacity(0.1),
                        blurRadius: 7,
                        offset: const Offset(3, 4))
                  ],
                ),
              ),
            ),
            // face
            Positioned(
              left: 22,
              top: 0,
              width: w - 25,
              height: 175,
              child: Container(
                clipBehavior: Clip.antiAlias,
                decoration: BoxDecoration(
                  color: const Color(0xFFD8C7F5),
                  borderRadius: const BorderRadius.only(
                      topLeft: Radius.circular(11),
                      topRight: Radius.circular(22),
                      bottomRight: Radius.circular(21),
                      bottomLeft: Radius.circular(9)),
                  border: Border.all(color: t.light, width: 2),
                  boxShadow: [
                    BoxShadow(
                        color: const Color(0xFF2D203B).withOpacity(0.15),
                        blurRadius: 12,
                        offset: const Offset(4, 6))
                  ],
                ),
                child: Stack(fit: StackFit.expand, children: [
                  Image.asset(asset('archive-covers/$cover.png'), fit: BoxFit.cover),
                  Container(
                      decoration: BoxDecoration(
                          gradient: LinearGradient(
                              begin: const Alignment(-0.9, -0.4),
                              end: const Alignment(0.9, 0.4),
                              colors: [
                        Colors.transparent,
                        Colors.white.withOpacity(0.28),
                        Colors.transparent,
                        Colors.transparent,
                        Colors.white.withOpacity(0.2),
                        Colors.transparent
                      ],
                              stops: const [0.05, 0.14, 0.2, 0.62, 0.68, 0.74]))),
                  // bookmark
                  Positioned(top: -2, right: 13, child: _bookmark(t)),
                ]),
              ),
            ),
            // spine
            Positioned(
              left: -1,
              top: 8,
              width: 29,
              height: 176,
              child: ClipPath(
                clipper: _SpineClip(),
                child: Container(
                  decoration: BoxDecoration(
                      gradient: LinearGradient(colors: [t.deep, t.light, t.frame], stops: const [0, 0.52, 1])),
                  child: Padding(
                    padding: const EdgeInsets.only(left: 7, top: 52),
                    child: Align(
                      alignment: Alignment.topLeft,
                      child: RotatedBox(
                          quarterTurns: 1,
                          child: Text('EPISO', style: dm(8, w: FontWeight.w800, color: t.spineText, ls: 0.64))),
                    ),
                  ),
                ),
              ),
            ),
          ]),
        ),
      );
    });
  }

  Widget _bookmark(BookTone t) => SizedBox(
        width: 25,
        height: 48,
        child: Stack(children: [
          ClipPath(clipper: _BookmarkClip(1), child: Container(color: t.deep)),
          Positioned(
              left: 2,
              right: 2,
              top: 2,
              bottom: 2,
              child: ClipPath(
                  clipper: _BookmarkClip(0.96),
                  child: Container(
                      decoration: BoxDecoration(
                          gradient: LinearGradient(
                              begin: const Alignment(-0.7, -1),
                              end: const Alignment(0.7, 1),
                              colors: [t.light, t.frame]))))),
          Positioned(
              left: 9,
              top: 17,
              child: Container(
                  width: 7,
                  height: 7,
                  decoration: BoxDecoration(
                      color: const Color(0xFFFFF2A8),
                      shape: BoxShape.circle,
                      border: Border.all(color: Colors.white.withOpacity(0.48), width: 1)))),
        ]),
      );
}

class _SpineClip extends CustomClipper<Path> {
  @override
  Path getClip(Size s) => Path()
    ..moveTo(s.width * .12, s.height * .04)
    ..lineTo(s.width, 0)
    ..lineTo(s.width, s.height * .96)
    ..lineTo(0, s.height)
    ..close();
  @override
  bool shouldReclip(_) => false;
}

class _BookmarkClip extends CustomClipper<Path> {
  final double k;
  _BookmarkClip(this.k);
  @override
  Path getClip(Size s) => Path()
    ..moveTo(0, 0)
    ..lineTo(s.width, 0)
    ..lineTo(s.width, s.height * (k == 1 ? 1 : 0.96))
    ..lineTo(s.width / 2, s.height * (k == 1 ? 0.78 : 0.75))
    ..lineTo(0, s.height * (k == 1 ? 1 : 0.96))
    ..close();
  @override
  bool shouldReclip(_) => false;
}

class BookCard extends StatelessWidget {
  final String cover, tone, title, sub;
  final VoidCallback onTap;
  const BookCard(this.cover, this.tone, this.title, this.sub, this.onTap, {super.key});
  @override
  Widget build(BuildContext context) {
    return Tap(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(3, 0, 3, 2),
        child: Stack(clipBehavior: Clip.none, children: [
          Positioned(
              left: 0,
              right: 0,
              top: 168,
              child: FractionallySizedBox(
                  widthFactor: 0.84,
                  alignment: const Alignment(-0.7, 0),
                  child: Transform.translate(
                    offset: const Offset(9, 12),
                    child: Container(
                      height: 31,
                      decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(50),
                          boxShadow: [
                            BoxShadow(
                                color: const Color(0xFF3A264C).withOpacity(0.44), blurRadius: 13, spreadRadius: 2)
                          ]),
                    ),
                  ))),
          Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Padding(
                padding: const EdgeInsets.only(right: 10),
                child: BookObject(cover, tone)),
            Padding(
                padding: const EdgeInsets.fromLTRB(2, 11, 0, 3),
                child: Text(title, style: noto(14, w: FontWeight.w700))),
            Padding(
                padding: const EdgeInsets.only(left: 2),
                child: Text(sub, style: noto(10, color: C.muted))),
          ]),
        ]),
      ),
    );
  }
}

class ArchiveScreen extends StatefulWidget {
  const ArchiveScreen({super.key});
  @override
  State<ArchiveScreen> createState() => _ArchiveState();
}

class _ArchiveState extends State<ArchiveScreen> {
  bool searching = false;

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    return Column(children: [
      Header('나의 보관함',
          transparent: true,
          titleColor: C.ink,
          iconColor: C.ink,
          right: IconBtn(searching ? 'close' : 'search', color: C.ink, onTap: () {
            setState(() => searching = !searching);
            if (!searching) s.update(() => s.archiveQuery = '');
          })),
      Expanded(
        child: Scroll(nav: true, bottom: 25, [
          Padding(
            padding: const EdgeInsets.fromLTRB(2, 25, 2, 12),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              if (searching) ...[
                SearchField(hint: '책 제목 검색', autofocus: true, onChanged: (v) => s.update(() => s.archiveQuery = v)),
                const SizedBox(height: 20),
              ],
              Text('이야기 보관함', style: dm(9, color: C.purpleDark, ls: 1.35)),
              const SizedBox(height: 10),
              Text('함께 쌓아 온\n우리의 이야기책', style: jalnan(27, height: 1.35)),
              const SizedBox(height: 8),
              Text('${s.groupMade ? 4 : 3}권의 책 · ${s.savedNew ? 11 : 10}개의 에피소드',
                  style: noto(11, color: C.muted)),
            ]),
          ),
          Padding(
            padding: const EdgeInsets.only(top: 20, bottom: 40),
            child: LayoutBuilder(builder: (c, box) {
              final w = (box.maxWidth - 18) / 2;
              final cards = <Widget>[
                BookCard('blue-hills', 'white', '망원동 삼총사', '${s.savedNew ? 4 : 3}개의 에피소드',
                    () => s.openArchiveBook('mangwon')),
                BookCard('pink-hills', 'pink', '한강 산책부', '2개의 에피소드', () => s.openArchiveBook('hangang')),
                BookCard('star-meadow', 'yellow', '점심 원정대', '5개의 에피소드', () => s.openArchiveBook('lunch')),
                if (s.groupMade)
                  BookCard('star-meadow', 'yellow', s.groupName.isEmpty ? '새로운 모임' : s.groupName, '아직 에피소드가 없어요',
                      () => s.openArchiveBook('created')),
              ];
              final names = ['망원동 삼총사', '한강 산책부', '점심 원정대', if (s.groupMade) (s.groupName.isEmpty ? '새로운 모임' : s.groupName)];
              final k = searching ? s.archiveQuery.trim() : '';
              final shown = [for (var i = 0; i < cards.length; i++) if (k.isEmpty || names[i].contains(k)) cards[i]];
              if (shown.isEmpty) {
                return Padding(
                    padding: const EdgeInsets.symmetric(vertical: 50),
                    child: Center(child: Text('검색 결과가 없어요', style: noto(14, w: FontWeight.w700, color: C.muted))));
              }
              return Wrap(
                  spacing: 18,
                  runSpacing: 36,
                  children: [for (final c in shown) SizedBox(width: w, child: c)]);
            }),
          ),
        ]),
      ),
    ]);
  }
}

Future<ImageProvider?> pickImageWithConsent(BuildContext c, AppState s) async {
  if (!await ensureConsent(c, s, 'photo')) return null;
  return pickImage();
}
