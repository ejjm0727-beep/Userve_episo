import 'dart:async';
import 'package:flutter/material.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import 'package:qr_flutter/qr_flutter.dart';
import '../data.dart';
import '../data/account_api.dart';
import '../data/api_client.dart';
import '../data/social_api.dart';
import '../icons.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets.dart';
import '../dialogs.dart';
import 'part1.dart';

const _vi = Color(0xFF7253A6);
const _ink = Color(0xFF3E3152);

LinearGradient _btnGrad() => const LinearGradient(
    begin: Alignment(-0.7, -1), end: Alignment(0.7, 1), colors: [Color(0xFFB396E3), Color(0xFF9875D4)]);

Widget purpleButton(String t, VoidCallback? onTap, {Widget? icon}) => Tap(
      onTap: onTap,
      child: Opacity(
        opacity: onTap == null ? 0.5 : 1,
        child: Container(
          height: 54,
          decoration: BoxDecoration(
              gradient: _btnGrad(),
              borderRadius: BorderRadius.circular(18),
              boxShadow: [BoxShadow(color: const Color(0xFF664995).withOpacity(0.22), blurRadius: 26, offset: const Offset(0, 12))]),
          child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            if (icon != null) ...[icon, const SizedBox(width: 8)],
            Text(t, style: noto(14, w: FontWeight.w800, color: Colors.white)),
          ]),
        ),
      ),
    );

// ───────────────── 약관동의
class TermsScreen extends StatefulWidget {
  const TermsScreen({super.key});
  @override
  State<TermsScreen> createState() => _TermsState();
}

class _TermsState extends State<TermsScreen> {
  // 서버(GET /v1/me/agreements)가 내려 주는 7개 항목으로 문구를 덮어쓴다. 서버가 없어도 같은 항목으로 보인다.
  List<Agreement> items = const [
    Agreement('terms', '서비스이용약관', '', true),
    Agreement('privacy', '개인정보 수집·이용', '', true),
    Agreement('recording_ai', '대화 녹음 및 AI 분석', '대화 기록 및 웹툰 생성에 사용', true),
    Agreement('photo_ai', '프로필 사진 AI 참고', '웹툰 캐릭터를 그릴 때 얼굴 참고 이미지로 사용 (그림 AI(OpenAI)로 전송)', true),
    Agreement('camera', '카메라', 'QR로 모임에 참여할 때 사용', false),
    Agreement('photo', '사진', '프로필 사진을 고를 때 사용', false),
    Agreement('notification', '알림', '모임 초대·친구 요청 알림', false),
  ];
  final checked = <String, bool>{};
  bool busy = false;
  bool _c(int i) => checked[items[i].key] ?? false;
  bool get all => items.every((a) => checked[a.key] ?? false);
  bool get ok => items.every((a) => !a.required || (checked[a.key] ?? false));

  @override
  void initState() {
    super.initState();
    if (ApiClient.instance.enabled) _load();
  }

  Future<void> _load() async {
    try {
      final r = await AccountApi.agreements();
      if (!mounted || r.items.isEmpty) return;
      setState(() {
        items = r.items;
        for (final a in r.items) {
          if (a.agreed) checked[a.key] = true;
        }
      });
    } on ApiException catch (e) {
      if (mounted) AppScope.of(context).showToast(e.message);
    }
  }

  Future<void> _submit(AppState s) async {
    s.optIn
      ..clear()
      ..addAll([for (final k in const ['camera', 'photo', 'notification']) if (checked[k] == true) k]);
    s.agreed = checked['photo_ai'] == true;
    if (!ApiClient.instance.enabled) {
      s.go('profile');
      return;
    }
    setState(() => busy = true);
    try {
      final done = await AccountApi.saveAgreements({for (final a in items) a.key: checked[a.key] ?? false});
      if (done) {
        s.go('profile');
      } else {
        s.showToast('필수 항목에 모두 동의해 주세요.');
      }
    } on ApiException catch (e) {
      s.showToast(e.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final top = topInset(context);
    return Container(
      decoration: const BoxDecoration(
          gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [Color(0xFFF4EFFF), Color(0xFFEEF5FF), Color(0xFFFFF8E8)],
              stops: [0, 0.55, 1])),
      child: Stack(children: [
        Positioned(
            right: -60,
            top: -30,
            child: Container(
                width: 300,
                height: 300,
                decoration: const BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: RadialGradient(colors: [Color(0x66FFF0B8), Color(0x00FFF0B8)])))),
        Column(children: [
        SizedBox(height: top + 68, child: Center(child: Padding(padding: EdgeInsets.only(top: top), child: Text('약관동의', style: noto(17, w: FontWeight.w800, color: _ink))))),
        Expanded(
          child: Scroll(top: 12, bottom: 28, [
            Text('거의 다 왔어요', style: noto(12, w: FontWeight.w800, color: _vi, ls: 0.96)),
            const SizedBox(height: 14),
            Text('소중한 이야기를\n함께 담기 전에', style: noto(29, w: FontWeight.w700, height: 1.32, ls: -1.16, color: _ink)),
            const SizedBox(height: 12),
            Text('EPISO 이용을 위해 약관에 동의해 주세요.', style: noto(13, color: C.muted)),
            const SizedBox(height: 24),
            Tap(
              onTap: () => setState(() {
                final v = !all;
                for (final a in items) {
                  checked[a.key] = v;
                }
              }),
              child: Container(
                height: 66,
                padding: const EdgeInsets.symmetric(horizontal: 18),
                decoration: BoxDecoration(
                    color: const Color(0xFFFFF9E0),
                    borderRadius: BorderRadius.circular(999),
                    border: Border.all(color: const Color(0xFFFBE9A5)),
                    boxShadow: [BoxShadow(color: const Color(0xFF8A7A2E).withOpacity(0.12), blurRadius: 20, offset: const Offset(0, 8))]),
                child: Row(children: [
                  CheckControl(all, size: 26, radius: 9, borderColor: const Color(0xFFD8C5F2)),
                  const SizedBox(width: 14),
                  Text('전체 동의하기', style: noto(15, w: FontWeight.w800, color: C.purpleDark)),
                ]),
              ),
            ),
            const SizedBox(height: 20),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 8),
              decoration: BoxDecoration(
                  color: const Color(0xFFFBFBFE),
                  borderRadius: BorderRadius.circular(28),
                  boxShadow: [BoxShadow(color: const Color(0xFF533E71).withOpacity(0.12), blurRadius: 24, offset: const Offset(0, 10))]),
              child: Column(children: [
                for (var i = 0; i < items.length; i++) ...[
                  if (i > 0) const Divider(height: 1, color: Color(0xFFE6E2EE)),
                  Tap(
                    onTap: () => setState(() => checked[items[i].key] = !_c(i)),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 13),
                      child: Row(children: [
                        CheckControl(_c(i), size: 26, radius: 9, borderColor: const Color(0xFFD8C5F2)),
                        const SizedBox(width: 14),
                        Expanded(
                            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text.rich(TextSpan(children: [
                            TextSpan(
                                text: items[i].required ? '[ 필수 ] ' : '[ 선택 ] ',
                                style: noto(14, w: FontWeight.w800, color: items[i].required ? C.purpleDark : const Color(0xFF8A8192))),
                            TextSpan(text: items[i].label, style: noto(14, color: C.ink)),
                          ])),
                          if (items[i].description.isNotEmpty) ...[
                            const SizedBox(height: 3),
                            Text(items[i].description, style: noto(10, color: const Color(0xFF8A8192))),
                          ],
                        ])),
                        Container(
                            width: 36,
                            height: 36,
                            decoration: const BoxDecoration(color: Color(0xFFF0E8FF), shape: BoxShape.circle),
                            child: const Center(child: Ico('chevron', size: 17, color: C.purpleDark))),
                      ]),
                    ),
                  ),
                ],
              ]),
            ),
            const SizedBox(height: 22),
            Tap(
              onTap: ok && !busy ? () => _submit(s) : null,
              child: Container(
                height: 58,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                    gradient: ok && !busy ? _btnGrad() : null,
                    color: ok && !busy ? null : const Color(0xFFDAD0E8),
                    borderRadius: BorderRadius.circular(20)),
                child: Text('동의하고 계속', style: noto(15, w: FontWeight.w800, color: Colors.white)),
              ),
            ),
          ]),
        ),
        ]),
      ]),
    );
  }
}

// ───────────────── QR 무늬 (임의 패턴)
class QrGlyph extends StatelessWidget {
  final double size;
  final Color color;
  const QrGlyph({super.key, this.size = 160, this.color = const Color(0xFF2D2A3C)});
  @override
  Widget build(BuildContext context) => CustomPaint(size: Size(size, size), painter: _QrPainter(color));
}

class _QrPainter extends CustomPainter {
  final Color color;
  _QrPainter(this.color);
  static const n = 21;
  @override
  void paint(Canvas c, Size s) {
    final u = s.width / n;
    final p = Paint()..color = color;
    final bg = Paint()..color = Colors.white;
    void finder(int x, int y) {
      c.drawRect(Rect.fromLTWH(x * u, y * u, 7 * u, 7 * u), p);
      c.drawRect(Rect.fromLTWH((x + 1) * u, (y + 1) * u, 5 * u, 5 * u), bg);
      c.drawRect(Rect.fromLTWH((x + 2) * u, (y + 2) * u, 3 * u, 3 * u), p);
    }

    var seed = 7;
    bool rnd() {
      seed = (seed * 1103515245 + 12345) & 0x7fffffff;
      return (seed >> 16) % 5 < 2;
    }

    for (var y = 0; y < n; y++) {
      for (var x = 0; x < n; x++) {
        final inFinder = (x < 8 && y < 8) || (x > 12 && y < 8) || (x < 8 && y > 12);
        if (!inFinder && rnd()) c.drawRect(Rect.fromLTWH(x * u, y * u, u + 0.4, u + 0.4), p);
      }
    }
    for (final (x, y) in [(0, 0), (14, 0), (0, 14)]) {
      c.drawRect(Rect.fromLTWH((x - (x == 14 ? 1 : 0)) * u, (y - (y == 14 ? 1 : 0)) * u, 9 * u, 9 * u), bg);
      finder(x, y);
    }
  }

  @override
  bool shouldRepaint(_) => false;
}

// ───────────────── 모임 초대 (QR)
class QrInviteScreen extends StatefulWidget {
  const QrInviteScreen({super.key});
  @override
  State<QrInviteScreen> createState() => _QrInviteState();
}

class _QrInviteState extends State<QrInviteScreen> {
  int left = 600;
  Timer? t, poll;
  String? payload; // 서버가 발급한 join_url (서버 모드)
  DateTime? expiresAt;

  /// 서버에서 초대 코드를 받는다. 새로 받으면 예전 코드는 바로 만료된다.
  Future<void> _issue() async {
    final s = AppScope.of(context);
    try {
      final c = await SocialApi.createInviteCode(s.qrGroupId);
      if (!mounted) return;
      setState(() {
        payload = c.joinUrl;
        expiresAt = c.expiresAt;
        left = c.expiresAt.difference(DateTime.now()).inSeconds.clamp(0, 600);
      });
    } on ApiException catch (e) {
      s.showToast(e.message);
    }
  }

  @override
  void initState() {
    super.initState();
    t = Timer.periodic(const Duration(seconds: 1), (_) {
      final e = expiresAt;
      if (e != null) {
        final r = e.difference(DateTime.now()).inSeconds.clamp(0, 600);
        if (r != left) setState(() => left = r);
      } else if (left > 0 && !AppScope.of(context).online) {
        setState(() => left--);
      }
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final s = AppScope.of(context);
      if (!s.online) return;
      _issue();
      poll = Timer.periodic(const Duration(seconds: 4), (_) => s.refreshGroup(s.qrGroupId)); // 참여 현황
    });
  }

  @override
  void dispose() {
    t?.cancel();
    poll?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final mm = (left ~/ 60).toString().padLeft(2, '0'), ss = (left % 60).toString().padLeft(2, '0');
    final joinedIds = s.online ? s.joinedOf(s.qrGroupId) : s.groupFriends;
    final joined = 1 + joinedIds.length;
    final qrGroup = s.online ? s.homeGroups.where((g) => g.id == s.qrGroupId).toList() : <GroupSummary>[];
    return Container(
      decoration: const BoxDecoration(
          gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [Color(0xFFD5C9FF), Color(0xFFE4DAFF), Color(0xFFF3EAFF)])),
      child: Stack(children: [
        Positioned(left: 0, right: 0, bottom: 0, child: Opacity(opacity: 0.9, child: Image.asset(asset('generation-loading/front-clouds.png'), fit: BoxFit.fitWidth))),
        Positioned(left: -30, right: -30, top: 330, child: Opacity(opacity: 0.45, child: Image.asset(asset('generation-loading/edge-clouds.png'), fit: BoxFit.fitWidth))),
        for (final p in const [(30.0, 96.0, 22.0), (352.0, 118.0, 12.0), (-4.0, 262.0, 26.0), (366.0, 372.0, 14.0), (8.0, 440.0, 14.0), (372.0, 560.0, 12.0)])
          Positioned(left: p.$1, top: p.$2, child: Ico('spark', size: p.$3, color: const Color(0xFFFFF0A8), fill: const Color(0xFFFFF0A8))),
        Column(children: [
          Header('모임 초대', transparent: true, onBack: () => s.go('createGroup')),
          Expanded(
            child: Scroll(top: 8, bottom: 24, [
              Align(
                alignment: Alignment.centerLeft,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 11),
                  decoration: BoxDecoration(
                      color: const Color(0xFFFFF4B3),
                      borderRadius: BorderRadius.circular(999),
                      boxShadow: [BoxShadow(color: const Color(0xFF6A56A0).withOpacity(0.15), blurRadius: 14, offset: const Offset(0, 6))]),
                  child: Text(s.online ? (qrGroup.isEmpty ? '모임' : qrGroup.first.name) : (s.groupName.trim().isEmpty ? '새로운 모임' : s.groupName.trim()), style: noto(15, w: FontWeight.w800, color: const Color(0xFF7253A6))),
                ),
              ),
              const SizedBox(height: 18),
              Text('함께할 사람을\n모임에 불러주세요', style: noto(27, w: FontWeight.w700, height: 1.32, ls: -1.08, color: _ink)),
              const SizedBox(height: 12),
              Text('QR 코드를 보여주거나 공유하면\n친구들이 모임에 참여할 수 있어요.', style: noto(12, color: C.muted, height: 1.55)),
              const SizedBox(height: 24),
              Center(
                child: Container(
                  width: 260,
                  padding: const EdgeInsets.fromLTRB(0, 28, 0, 20),
                  decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(34),
                      boxShadow: [BoxShadow(color: const Color(0xFF4D3A7A).withOpacity(0.18), blurRadius: 30, offset: const Offset(0, 14))]),
                  child: Column(children: [
                    QrImageView(data: s.online ? (payload ?? 'episo://join') : qrInvitePayload(s), size: 168, padding: EdgeInsets.zero, eyeStyle: const QrEyeStyle(eyeShape: QrEyeShape.square, color: Color(0xFF2D2A3C)), dataModuleStyle: const QrDataModuleStyle(dataModuleShape: QrDataModuleShape.square, color: Color(0xFF2D2A3C))),
                    const SizedBox(height: 20),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 9),
                      decoration: BoxDecoration(borderRadius: BorderRadius.circular(999), border: Border.all(color: C.purpleDark)),
                      child: Tap(
                      onTap: s.online && left == 0 ? _issue : null,
                      child: Text(s.online && left == 0 ? 'QR 다시 받기' : 'QR 유효시간  $mm:$ss', style: noto(12, color: C.purpleDark))),
                    ),
                  ]),
                ),
              ),
              const SizedBox(height: 22),
              Container(
                padding: const EdgeInsets.fromLTRB(18, 16, 18, 14),
                decoration: BoxDecoration(
                    color: const Color(0xFFFBFAFF), borderRadius: BorderRadius.circular(26), boxShadow: [BoxShadow(color: const Color(0xFF533E71).withOpacity(0.1), blurRadius: 24, offset: const Offset(0, 10))]),
                child: Column(children: [
                  Row(children: [
                    Text('참여 현황', style: noto(14, w: FontWeight.w800, color: Colors.black)),
                    const Spacer(),
                    Text('$joined / 4 명', style: noto(13, w: FontWeight.w800, color: C.purpleDark)),
                  ]),
                  const SizedBox(height: 12),
                  Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                    for (var i = 0; i < 4; i++)
                      Column(children: [
                        i < joined
                            ? Container(
                                decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: const Color(0xFFC3A9EA))),
                                child: Avatar(i == 0 ? s.displayName : s.nick(s.friendById(joinedIds[i - 1])), size: 54, border: false, image: i == 0 ? s.profilePhoto : null, photoUrl: i == 0 ? null : s.friendById(joinedIds[i - 1]).photoUrl))
                            : CustomPaint(
                                painter: _DashedCirclePainter(const Color(0xFFC3A9EA)),
                                child: Container(
                                    width: 54,
                                    height: 54,
                                    decoration: const BoxDecoration(shape: BoxShape.circle, color: Color(0xFFF3ECFF)),
                                    child: const Center(child: Ico('plus', size: 26, color: Color(0xFF9B7BD3))))),
                        const SizedBox(height: 4),
                        Text(i == 0 ? '나' : (i < joined ? '참여중' : '참여대기'), style: noto(10, color: const Color(0xFF8A8192))),
                      ]),
                  ]),
                ]),
              ),
              const SizedBox(height: 18),
              purpleButton('모임방 들어가기', () {
                if (s.online) {
                  s.openGroup(s.qrGroupId);
                  return;
                }
                s.groupMade = true;
                s.openGroup('created');
              }),
            ]),
          ),
        ]),
      ]),
    );
  }
}

class _DashedCirclePainter extends CustomPainter {
  final Color color;
  _DashedCirclePainter(this.color);
  @override
  void paint(Canvas c, Size s) {
    final p = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.2;
    final r = (s.width < s.height ? s.width : s.height) / 2 - 0.6;
    const n = 26;
    for (var i = 0; i < n; i++) {
      final a = i * 6.2831853 / n;
      c.drawArc(Rect.fromCircle(center: Offset(s.width / 2, s.height / 2), radius: r), a, 6.2831853 / n * 0.55, false, p);
    }
  }

  @override
  bool shouldRepaint(_) => false;
}

// ───────────────── QR로 모임 참여 (스캔)
class QrScanScreen extends StatefulWidget {
  const QrScanScreen({super.key});
  @override
  State<QrScanScreen> createState() => _QrScanState();
}

class _QrScanState extends State<QrScanScreen> with SingleTickerProviderStateMixin {
  late final ac = AnimationController(vsync: this, duration: const Duration(milliseconds: 1800))..repeat(reverse: true);
  bool handled = false;
  DateTime _lastWarn = DateTime(2000);

  void _onDetect(BarcodeCapture cap) {
    if (handled) return;
    final v = cap.barcodes.isEmpty ? null : cap.barcodes.first.rawValue;
    if (v == null) return;
    final s = AppScope.of(context);
    if (isEpisoInvite(v)) {
      handled = true;
      if (s.online) {
        _joinWithServer(s, v);
        return;
      }
      s.showToast('QR로 모임에 참여했어요');
      s.go('home');
    } else if (DateTime.now().difference(_lastWarn).inSeconds >= 3) {
      _lastWarn = DateTime.now();
      s.showToast('EPISO 모임 QR 코드가 아니에요');
    }
  }

  /// QR 에 든 주소(`episo://join?group=…&code=…`)의 code 로 미리 보기 → 확인 → 참여
  Future<void> _joinWithServer(AppState s, String url) async {
    final code = Uri.tryParse(url)?.queryParameters['code'];
    if (code == null || code.isEmpty) {
      handled = false;
      s.showToast('EPISO 모임 QR 코드가 아니에요');
      return;
    }
    try {
      final p = await SocialApi.previewInvite(code);
      if (!mounted) return;
      if (p.alreadyMember) {
        s.showToast('이미 참여 중인 모임이에요');
        s.go('home');
        return;
      }
      await episoDialog(context,
          tail: false,
          title: '\x27${p.groupName}\x27 모임에 참여할까요?',
          body: '현재 ${p.memberCount}명이 함께하고 있어요.',
          actions: [
            dlgBtn(context, '참여하기', () async {
              Navigator.pop(context);
              try {
                await SocialApi.joinByInvite(code);
                s.showToast('QR로 모임에 참여했어요');
                await s.loadSocial();
                s.go('home');
              } on ApiException catch (e) {
                s.showToast(e.message);
                handled = false;
              }
            }),
            dlgBtn(context, '취소', () {
              Navigator.pop(context);
              handled = false;
            }, primary: false),
          ]);
      handled = false; // 팝업을 그냥 닫은 경우에도 다시 스캔할 수 있게
    } on ApiException catch (e) {
      s.showToast(e.message); // 만료됐거나 없는 코드 등
      handled = false;
    }
  }

  @override
  void dispose() {
    ac.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    const yel = Color(0xFFFFF0A8);
    return Container(
      color: const Color(0xFF262338),
      child: Column(children: [
        Header('QR로 모임 참여', transparent: true, titleColor: Colors.white, iconColor: Colors.white, onBack: () => s.go('home')),
        const SizedBox(height: 40),
        Text('모임장의 QR 코드를\n스캔해 모임에 참여해 주세요', textAlign: TextAlign.center, style: noto(20, color: Colors.white, height: 1.6)),
        const Spacer(),
        SizedBox(
          width: 250,
          height: 250,
          child: Stack(children: [
            Container(decoration: BoxDecoration(color: Colors.white.withOpacity(0.1), borderRadius: BorderRadius.circular(22), border: Border.all(color: Colors.white24))),
            Positioned.fill(
                child: ClipRRect(
                    borderRadius: BorderRadius.circular(22),
                    child: MobileScanner(
                      onDetect: _onDetect,
                      errorBuilder: (c, e) => Stack(alignment: Alignment.center, children: [
                        Opacity(opacity: 0.2, child: const QrGlyph(size: 120, color: Colors.white)),
                        Positioned(
                            bottom: 14,
                            child: Text('카메라를 사용할 수 없어요', style: noto(10, color: Colors.white54))),
                      ]),
                    ))),
            AnimatedBuilder(
                animation: ac,
                builder: (_, __) => Positioned(left: 16, right: 16, top: 30 + ac.value * 190, child: Container(height: 3, color: Colors.white))),
            Positioned.fill(child: CustomPaint(painter: _CornerPainter(yel))),
          ]),
        ),
        const Spacer(),
        Text('QR 코드가 인식되면 자동으로 참여해요', style: noto(13, color: Colors.white)),
        const SizedBox(height: 90),
      ]),
    );
  }
}

class _CornerPainter extends CustomPainter {
  final Color color;
  _CornerPainter(this.color);
  @override
  void paint(Canvas c, Size s) {
    final p = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 5
      ..strokeCap = StrokeCap.round;
    const l = 36.0, r = 4.0;
    final w = s.width, h = s.height;
    final glow = Paint()
      ..color = color.withOpacity(0.7)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 9
      ..strokeCap = StrokeCap.round
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 7);
    c.drawPath(
        Path()
          ..moveTo(r, l)..lineTo(r, r)..lineTo(l, r)
          ..moveTo(s.width - l, r)..lineTo(s.width - r, r)..lineTo(s.width - r, l)
          ..moveTo(r, s.height - l)..lineTo(r, s.height - r)..lineTo(l, s.height - r)
          ..moveTo(s.width - l, s.height - r)..lineTo(s.width - r, s.height - r)..lineTo(s.width - r, s.height - l),
        glow);
    c.drawPath(Path()..moveTo(r, l)..lineTo(r, r)..lineTo(l, r), p);
    c.drawPath(Path()..moveTo(w - l, r)..lineTo(w - r, r)..lineTo(w - r, l), p);
    c.drawPath(Path()..moveTo(r, h - l)..lineTo(r, h - r)..lineTo(l, h - r), p);
    c.drawPath(Path()..moveTo(w - l, h - r)..lineTo(w - r, h - r)..lineTo(w - r, h - l), p);
  }

  @override
  bool shouldRepaint(_) => false;
}

// ───────────────── 친구 초대하기 바텀시트
void showInviteFriends(BuildContext context, AppState s) {
  var q = '';
  showModalBottomSheet(
    context: context,
    isScrollControlled: true,
    backgroundColor: Colors.transparent,
    constraints: const BoxConstraints(maxWidth: 430),
    builder: (c) => StatefulBuilder(builder: (c, setS) {
      final list = s.visibleFriends.where((f) => q.isEmpty || s.nick(f).contains(q) || f.handle.contains(q)).toList();
      return Container(
        padding: EdgeInsets.fromLTRB(22, 14, 22, 22 + MediaQuery.of(c).viewInsets.bottom),
        decoration: const BoxDecoration(color: Color(0xFFF4EDFD), borderRadius: BorderRadius.vertical(top: Radius.circular(32))),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Center(child: Container(width: 48, height: 5, margin: const EdgeInsets.only(bottom: 18), decoration: BoxDecoration(color: const Color(0xFFD8CBEF), borderRadius: BorderRadius.circular(9)))),
          Row(children: [
            Expanded(child: Text('친구 초대하기', style: noto(22, w: FontWeight.w800, color: _ink))),
            Tap(
                onTap: () => Navigator.pop(c),
                child: Container(
                    width: 40,
                    height: 40,
                    decoration: const BoxDecoration(color: Color(0xFFE6DAFA), shape: BoxShape.circle),
                    child: const Center(child: Ico('close', size: 18, color: _ink)))),
          ]),
          const SizedBox(height: 6),
          Text('함께할 친구를 선택해 주세요. (최대 3명)', style: noto(12, color: C.muted)),
          const SizedBox(height: 16),
          Container(
            height: 54,
            padding: const EdgeInsets.symmetric(horizontal: 16),
            decoration: BoxDecoration(color: const Color(0xFFFFF8D2), borderRadius: BorderRadius.circular(20)),
            child: Row(children: [
              const Ico('search', size: 20, color: Color(0xFF9B7BD3)),
              const SizedBox(width: 12),
              Expanded(
                  child: TextField(
                      onChanged: (v) => setS(() => q = v.trim()),
                      style: noto(13),
                      decoration: InputDecoration(border: InputBorder.none, isCollapsed: true, hintText: '친구 이름 검색', hintStyle: noto(13, color: C.muted)))),
            ]),
          ),
          const SizedBox(height: 14),
          Flexible(
            child: ListView(shrinkWrap: true, children: [
              for (final f in list)
                Tap(
                  onTap: () {
                    final sel = s.groupFriends.contains(f.id);
                    if (!sel && s.groupFriends.length >= 3) {
                      s.showToast('친구는 최대 3명까지 초대할 수 있어요');
                      return;
                    }
                    s.toggleIn(s.groupFriends, f.id);
                    setS(() {});
                    final d = s.duplicateGroup();
                    if (d != null) {
                      Navigator.pop(c);
                      showDuplicateGroup(context, s, d);
                    }
                  },
                  child: Container(
                    margin: const EdgeInsets.only(bottom: 10),
                    padding: const EdgeInsets.fromLTRB(14, 12, 16, 12),
                    decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(26), border: Border.all(color: const Color(0xFFE6DFF3))),
                    child: Row(children: [
                      Avatar(s.nick(f), color: f.color, photoUrl: f.photoUrl, size: 50),
                      const SizedBox(width: 14),
                      Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(s.nick(f), style: noto(15, w: FontWeight.w800)),
                        Text(f.handle, style: noto(11, color: C.muted)),
                      ])),
                      CheckControl(s.groupFriends.contains(f.id), size: 28, radius: 10, borderColor: const Color(0xFFD8C5F2)),
                    ]),
                  ),
                ),
            ]),
          ),
          const SizedBox(height: 6),
          purpleButton('선택 완료', () => Navigator.pop(c)),
        ]),
      );
    }),
  );
}

// ───────────────── 새 모임 만들기 (새 UI)
class CreateGroupScreen2 extends StatelessWidget {
  const CreateGroupScreen2({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final ready = s.groupName.trim().isNotEmpty && s.groupFriends.isNotEmpty;
    return Column(children: [
      Header('새 모임 만들기', transparent: true, titleColor: _ink, onBack: () => s.go(s.createGroupReturnScreen)),
      Expanded(
        child: Scroll(top: 20, bottom: 30, [
          Padding(
            padding: const EdgeInsets.only(top: 34, bottom: 34),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('어떤 모임인가요?', style: noto(29, height: 1.32, ls: -1.16, color: _ink)),
              const SizedBox(height: 12),
              Text('모임은 앞으로의 에피소드가 차곡차곡 담길 한 권의 책이 돼요.', style: noto(13, color: C.muted, height: 1.65)),
            ]),
          ),
          _NameField(),
          Padding(
              padding: const EdgeInsets.fromLTRB(3, 30, 3, 14),
              child: Text('모임 참여 방법', style: noto(15, w: FontWeight.w800, color: _ink))),
          Tap(
            onTap: () async {
              if (s.groupName.trim().isEmpty) {
                s.showToast('모임 이름을 먼저 입력해 주세요');
                return;
              }
              if (_nameTaken(s)) {
                _showNameTaken(context, s.groupName.trim());
                return;
              }
              if (s.online) {
                if (s.groupFriends.isEmpty) {
                  s.showToast('QR 초대를 쓰려면 먼저 친구를 한 명 이상 골라 주세요');
                  return;
                }
                final id = await s.createServerGroup();
                if (id == null) return;
                s.qrGroupId = id;
                s.groupName = '';
                s.groupFriends = [];
                s.go('qrInvite');
                return;
              }
              s.groupMade = true;
              s.selectedGroupId = 'created';
              s.go('qrInvite');
            },
            child: Container(
              height: 178,
              padding: const EdgeInsets.symmetric(horizontal: 26),
              decoration: BoxDecoration(
                  color: const Color(0xFFFFF6C6),
                  borderRadius: BorderRadius.circular(28),
                  border: Border.all(color: const Color(0xFFD9C6F0)),
                  boxShadow: [BoxShadow(color: const Color(0xFF533E71).withOpacity(0.1), blurRadius: 24, offset: const Offset(0, 10))]),
              child: Row(children: [
                Container(
                    width: 120,
                    height: 120,
                    decoration: BoxDecoration(color: const Color(0xFFECE3FA), borderRadius: BorderRadius.circular(24)),
                    child: const Center(child: Ico('qr', size: 82, color: Color(0xFF9B7BD3), stroke: 2.6))),
                const SizedBox(width: 18),
                Expanded(
                    child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                  Text('QR 코드로\n함께해요', textAlign: TextAlign.center, style: noto(22, w: FontWeight.w800, height: 1.3, color: const Color(0xFF2D2640))),
                  const SizedBox(height: 14),
                  Text('모임을 만들고\n누구나 함께 할 수 있어요', textAlign: TextAlign.center, style: noto(11, color: C.muted, height: 1.5)),
                ])),
              ]),
            ),
          ),
          const SizedBox(height: 14),
          Tap(
            onTap: () => showInviteFriends(context, s),
            child: Container(
              padding: const EdgeInsets.fromLTRB(14, 12, 16, 12),
              decoration: BoxDecoration(
                  color: const Color(0xFFE6DAFA),
                  borderRadius: BorderRadius.circular(24),
                  border: Border.all(color: const Color(0xFFD9C6F0)),
                  boxShadow: [BoxShadow(color: const Color(0xFF533E71).withOpacity(0.1), blurRadius: 20, offset: const Offset(0, 8))]),
              child: Row(children: [
                SizedBox(
                  width: 56,
                  height: 56,
                  child: Stack(clipBehavior: Clip.none, children: [
                    Container(
                        width: 52,
                        height: 52,
                        decoration: BoxDecoration(color: const Color(0xFFFFF4B3), borderRadius: BorderRadius.circular(18)),
                        child: const Center(child: Ico('users', size: 22, color: Color(0xFF7253A6)))),
                    Positioned(
                        right: 0,
                        bottom: 0,
                        child: Container(
                            width: 20,
                            height: 20,
                            decoration: BoxDecoration(color: const Color(0xFFA886DC), shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 2)),
                            child: const Center(child: Ico('camera', size: 10, color: Colors.white)))),
                  ]),
                ),
                const SizedBox(width: 14),
                Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('친구 초대하기', style: noto(14, w: FontWeight.w800, color: _ink)),
                  const SizedBox(height: 3),
                  Text(s.groupFriends.isEmpty ? '등록된 친구를 초대할 수 있어요.' : '${s.groupFriends.length}명 선택됨', style: noto(10, color: C.muted)),
                ])),
                Container(
                    width: 34,
                    height: 34,
                    decoration: const BoxDecoration(color: Color(0xFFFFF4B3), shape: BoxShape.circle),
                    child: const Center(child: Ico('chevron', size: 17, color: C.purpleDark))),
              ]),
            ),
          ),
          if (s.groupFriends.isNotEmpty) ...[
            const SizedBox(height: 28),
            purpleButton('모임방 들어가기', ready
                ? () {
                    if (_nameTaken(s)) {
                      _showNameTaken(context, s.groupName.trim());
                      return;
                    }
                    s.groupMade = true;
                    s.showToast('초대장을 보냈어요');
                    s.go(s.createGroupReturnScreen);
                  }
                : null),
          ],
        ]),
      ),
    ]);
  }
}

/// 이미 있는 모임 이름인지(공백/대소문자 무시). 방금 만든 'created' 모임은 제외.
bool _nameTaken(AppState s) {
  final n = s.groupName.trim().toLowerCase();
  return s.homeGroups.any((g) => g.id != 'created' && g.name.trim().toLowerCase() == n);
}

void _showNameTaken(BuildContext c, String name) => episoDialog(c,
    title: '이미 있는 모임 이름이에요',
    body: '\'$name\' 모임이 이미 있어서 만들 수 없어요.\n다른 이름을 입력해 주세요.',
    actions: [dlgBtn(c, '확인', () => Navigator.pop(c))]);

class _NameField extends StatefulWidget {
  @override
  State<_NameField> createState() => _NameFieldState();
}

class _NameFieldState extends State<_NameField> {
  late final c = TextEditingController(text: AppScope.of(context).groupName);
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Padding(
          padding: const EdgeInsets.fromLTRB(3, 0, 0, 12),
          child: Text('모임 이름', style: noto(13, w: FontWeight.w800, color: const Color(0xFF4C3C5A)))),
      Container(
        height: 56,
        padding: const EdgeInsets.fromLTRB(24, 0, 20, 0),
        decoration: BoxDecoration(
            color: Colors.white.withOpacity(0.9),
            borderRadius: BorderRadius.circular(999),
            border: Border.all(color: const Color(0xFFD9CCF0)),
            boxShadow: [BoxShadow(color: const Color(0xFF533E71).withOpacity(0.07), blurRadius: 14, offset: const Offset(0, 5))]),
        child: Row(children: [
          Expanded(
              child: TextField(
            controller: c,
            maxLength: 16,
            onChanged: (v) => s.update(() => s.groupName = v),
            style: noto(14),
            cursorColor: C.purple,
            decoration: InputDecoration(
                border: InputBorder.none,
                isCollapsed: true,
                counterText: '',
                hintText: '예: 금요일 저녁 클럽',
                hintStyle: noto(14, w: FontWeight.w800, color: const Color(0xFFB4AEBA))),
          )),
          Text('${s.groupName.length}/16', style: noto(11, color: const Color(0xFF9A93A3))),
        ]),
      ),
    ]);
  }
}

// ───────────────── 모임원 서랍
void showMemberSheet(BuildContext context, AppState s, GroupSummary g) {
  showGeneralDialog(
    context: context,
    barrierDismissible: true,
    barrierLabel: 'close',
    barrierColor: const Color(0x66241C2B),
    transitionDuration: const Duration(milliseconds: 260),
    transitionBuilder: (c, a, _, child) => SlideTransition(
        position: Tween(begin: const Offset(1, 0), end: Offset.zero).animate(CurvedAnimation(parent: a, curve: Curves.easeOutCubic)), child: child),
    pageBuilder: (c, _, __) => Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 430),
        child: Align(
      alignment: Alignment.centerRight,
      child: Material(
        color: Colors.transparent,
        child: StatefulBuilder(builder: (c, setS) {
      final ids = s.membersOf(g.id);
      final mine = s.visibleFriends.map((f) => f.id).toSet();
      Widget row(String name, String handle, Color color, {ImageProvider? image, String? photoUrl, Widget? trailing}) => Container(
            margin: const EdgeInsets.only(bottom: 10),
            padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
            decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(26), border: Border.all(color: const Color(0xFFE6DFF3)), boxShadow: [BoxShadow(color: const Color(0xFF533E71).withOpacity(0.06), blurRadius: 18, offset: const Offset(0, 8))]),
            child: Row(children: [
              Avatar(name.replaceAll(' (나)', ''), color: color, image: image, photoUrl: photoUrl, size: 52),
              const SizedBox(width: 14),
              Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(name, style: noto(15, w: FontWeight.w800)),
                Text(handle, style: noto(11, color: C.muted)),
              ])),
              if (trailing != null) trailing,
            ]),
          );
      return Container(
        width: 310,
        height: double.infinity,
        padding: EdgeInsets.fromLTRB(20, MediaQuery.of(c).padding.top + 28, 20, 24),
        decoration: const BoxDecoration(color: Color(0xFFF3ECFD), borderRadius: BorderRadius.horizontal(left: Radius.circular(32))),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const SizedBox(height: 16),
          Text.rich(TextSpan(children: [
            TextSpan(text: '모임원  ', style: noto(20, w: FontWeight.w800, color: Colors.black)),
            TextSpan(text: '${ids.length + 1}명', style: noto(20, w: FontWeight.w800, color: C.purpleDark)),
          ])),
          const SizedBox(height: 14),
          Expanded(
            child: ListView(shrinkWrap: true, children: [
              row('${s.displayName} (나)', '@me', const Color(0xFFDDCCFA), image: s.profilePhoto),
              for (final id in ids)
                Builder(builder: (_) {
                  final f = s.friendById(id);
                  final isFriend = mine.contains(id);
                  return row(s.nick(f), f.handle, f.color, photoUrl: f.photoUrl,
                      trailing: Tap(
                          onTap: () {
                            if (isFriend) {
                              s.showToast('이미 친구예요');
                              return;
                            }
                            Navigator.pop(c);
                            if (s.online) {
                              s.serverDo(() => SocialApi.sendRequest(f.id), ok: '${f.name}님에게 친구 요청을 보냈어요', reload: false);
                              return;
                            }
                            s.showToast('${f.name}님에게 친구 요청을 보냈어요');
                          },
                          child: Container(
                              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
                              decoration: BoxDecoration(color: const Color(0xFFE7DDF8), borderRadius: BorderRadius.circular(999)),
                              child: Text('+ 친구 추가', style: noto(11, w: FontWeight.w800, color: C.purpleDark)))));
                }),
              const Padding(padding: EdgeInsets.fromLTRB(4, 8, 4, 18), child: Divider(height: 1, color: Color(0xFFD8CCEC))),
              Tap(
                onTap: () {
                  Navigator.pop(c);
                  s.groupName = g.name;
                  s.qrGroupId = g.id;
                  s.go('qrInvite');
                },
                child: Container(
                  padding: const EdgeInsets.symmetric(vertical: 16),
                  decoration: BoxDecoration(color: const Color(0xFFFFF8C8), borderRadius: BorderRadius.circular(20), boxShadow: [BoxShadow(color: const Color(0xFF533E71).withOpacity(0.08), blurRadius: 16, offset: const Offset(0, 8))]),
                  child: Column(children: [
                    Container(width: 46, height: 46, decoration: BoxDecoration(color: const Color(0xFFECE3FA), borderRadius: BorderRadius.circular(12)), child: const Center(child: Ico('qr', size: 34, color: Color(0xFF9B7BD3), stroke: 2.4))),
                    const SizedBox(height: 8),
                    Text('QR로 모임원 초대', style: noto(14, w: FontWeight.w800, color: _ink)),
                  ]),
                ),
              ),
            ]),
          ),
        ]),
      );
        }),
      ),
    ),
      ),
    ),
  );
}

// ───────────────── AI 오류 화면 (분석 / 생성)
class AiErrorView extends StatelessWidget {
  final bool generation;
  const AiErrorView(this.generation, {super.key});

  Widget _reason(String t, String d, {bool first = false}) => Container(
        margin: const EdgeInsets.only(bottom: 10),
        width: double.infinity,
        padding: const EdgeInsets.fromLTRB(18, 14, 18, 14),
        decoration: BoxDecoration(
            color: first ? const Color(0xFFFFF4D3) : Colors.white,
            borderRadius: BorderRadius.circular(22),
            border: first ? Border.all(color: const Color(0xFFE8C95E)) : null),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(t, style: noto(14, w: FontWeight.w800, color: _ink)),
          const SizedBox(height: 3),
          Text(d, style: noto(11, color: C.muted)),
        ]),
      );

  Widget _ok(String t) => Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(vertical: 14),
        decoration: BoxDecoration(color: const Color(0xFFDFF2E8), borderRadius: BorderRadius.circular(18)),
        child: Text(t, textAlign: TextAlign.center, style: noto(13, w: FontWeight.w800, color: const Color(0xFF3C8A68))),
      );

  Widget _white(String t, VoidCallback f) => Tap(
      onTap: f,
      child: Container(
          height: 56,
          alignment: Alignment.center,
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20), border: Border.all(color: const Color(0xFFDAD0E8))),
          child: Text(t, style: noto(14, w: FontWeight.w800, color: _ink))));

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final top = topInset(context);
    return Container(
      decoration: const BoxDecoration(
          gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [Color(0xFFDCD2FF), Color(0xFFCEDAFF), Color(0xFFEAE4FF)])),
      child: Column(children: [
        SizedBox(height: top + 68, child: Padding(padding: EdgeInsets.only(top: top), child: Center(child: Text(generation ? '웹툰 만들기' : 'AI 대화 분석', style: noto(17, w: FontWeight.w700, color: _ink))))),
        Expanded(
          child: Scroll(top: 0, bottom: 24, [
            SizedBox(
              height: 300,
              child: OverflowBox(
                maxWidth: 460,
                child: ShaderMask(
                  shaderCallback: (r) => const LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [Colors.transparent, Colors.black, Colors.black, Colors.transparent], stops: [0, 0.12, 0.88, 1]).createShader(r),
                  blendMode: BlendMode.dstIn,
                  child: Image.asset('assets/images/episo-error-art.png', width: 460, height: 300, fit: BoxFit.cover),
                ),
              ),
            ),
            const SizedBox(height: 12),
            Text(generation ? '그림을 완성하지 못했어요' : '장면을 찾기 어려웠어요', textAlign: TextAlign.center, style: noto(26, w: FontWeight.w800, color: const Color(0xFF594178), ls: -1)),
            const SizedBox(height: 8),
            Text(generation ? '비 오는 날의 우산 작전 · ${comicStyles[s.selectedStyle].name}' : '${s.activeGroup.name} · 00:48',
                textAlign: TextAlign.center, style: noto(12, color: C.muted)),
            const SizedBox(height: 22),
            if (generation) ...[
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(22)),
                child: Text(s.online && s.aiMessage.isNotEmpty ? s.aiMessage : '자동으로 한 번 더 그려봤지만 완성하지 못했어요. 잠시 뒤 다시 만들어주세요. 고른 장면과 그림체는 그대로 남아 있어요',
                    style: noto(13, color: const Color(0xFF594178), height: 1.55)),
              ),
              const SizedBox(height: 14),
              _ok('✓ 무료 1편과 생성권은 그대로예요'),
              const SizedBox(height: 50),
              purpleButton('다시 만들기', () => s.go('generation')),
              const SizedBox(height: 10),
              _white('다른 장면 고르기', () => s.go('scenes')),
            ] else ...[
              if (s.online && s.aiMessage.isNotEmpty)
                Container(
                  width: double.infinity,
                  margin: const EdgeInsets.only(bottom: 10),
                  padding: const EdgeInsets.all(18),
                  decoration: BoxDecoration(color: const Color(0xFFFFF4D3), borderRadius: BorderRadius.circular(22), border: Border.all(color: const Color(0xFFE8C95E))),
                  child: Text(s.aiMessage, style: noto(13, color: _ink, height: 1.55)),
                ),
              Padding(padding: const EdgeInsets.only(left: 6, bottom: 10), child: Text('이런 이유일 수 있어요', style: noto(15, w: FontWeight.w800, color: _ink))),
              _reason('말소리가 1분 보다 짧아요', '이번 녹음에서 대화가 48초만 들렸어요', first: true),
              _reason('주변 소리가 커요', '음악이나 소음이 목소리를 덮었어요'),
              _reason('한 사람 목소리만 들려요', '웹툰은 두 사람 이상의 대화로 만들어요'),
              const SizedBox(height: 6),
              _ok('✓ 무료 분석 횟수와 생성권은 그대로예요'),
              const SizedBox(height: 14),
              Row(children: [
                Expanded(child: _white('다른 녹음 고르기', () => s.go('review'))),
                const SizedBox(width: 12),
                Expanded(child: purpleButton('다시 시도', () => s.go('analysis'))),
              ]),
            ],
          ]),
        ),
      ]),
    );
  }
}

/// QR에 담길 초대 주소.
/// TODO(백엔드): 초대 코드는 서버에서 발급·검증해야 하므로, 연동 시 이 값을 서버가 내려준 코드로 교체.
// 초대 코드는 백엔드가 발급한 값으로 바꿔야 한다. (모임 구분도 코드로 한다)
// 짧을수록 QR 칸이 크고 또렷해서 글자 수를 줄여 둔 임시 값이다.
String qrInvitePayload(AppState s) => 'episo://join?c=DEMO-INVITE';

bool isEpisoInvite(String v) => v.startsWith('episo://join');
