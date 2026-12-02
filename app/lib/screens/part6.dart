import 'package:flutter/material.dart';
import '../dialogs.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  Widget _card(List<Widget> rows) => Container(
        decoration: BoxDecoration(
            color: Colors.white.withOpacity(0.9),
            borderRadius: BorderRadius.circular(20),
            border: Border.all(color: const Color(0xFFE9E1F3)),
            boxShadow: [BoxShadow(color: const Color(0xFF584279).withOpacity(0.06), blurRadius: 24, offset: const Offset(0, 8))]),
        child: Column(children: rows),
      );

  Widget _row(String title, {String? sub, Widget? trailing, VoidCallback? onTap, bool danger = false, bool last = false}) => Tap(
        onTap: onTap,
        child: Container(
          constraints: const BoxConstraints(minHeight: 64),
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
          decoration: BoxDecoration(
              border: last ? null : const Border(bottom: BorderSide(color: Color(0xFFEFE8F7)))),
          child: Row(children: [
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(title, style: noto(14, w: FontWeight.w700, color: danger ? C.red : const Color(0xFF443457))),
              if (sub != null) ...[
                const SizedBox(height: 3),
                Text(sub, style: noto(11, color: C.muted)),
              ],
            ])),
            if (trailing != null) trailing,
          ]),
        ),
      );

  void _rename(BuildContext context, AppState s) {
    final ctrl = TextEditingController(text: s.displayName);
    episoDialog(context,
        title: '이름 변경',
        content: TextField(
          controller: ctrl,
          maxLength: 12,
          style: noto(14),
          decoration: InputDecoration(
              filled: true,
              fillColor: Colors.white,
              counterText: '',
              contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: Color(0xFFE2DCED))),
              enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: Color(0xFFE2DCED))),
              focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: C.purple, width: 1.5))),
        ),
        actions: [
          dlgBtn(context, '저장', () {
            final v = ctrl.text.trim();
            Navigator.pop(context);
            if (v.isNotEmpty) {
              s.update(() => s.name = v);
              s.showToast('이름을 바꿨어요');
            }
          }),
          dlgBtn(context, '취소', () => Navigator.pop(context), primary: false),
        ]);
  }

  void _logout(BuildContext context, AppState s) {
    episoDialog(context, title: '로그아웃할까요?', body: '프로필 만들기 화면으로 돌아가요.', actions: [
      dlgBtn(context, '로그아웃', () {
        Navigator.pop(context);
        s.update(() {
          s.name = '';
          s.profilePhoto = null;
          s.agreed = false;
        });
        s.go('profile');
      }, danger: true),
      dlgBtn(context, '취소', () => Navigator.pop(context), primary: false),
    ]);
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    return Column(children: [
      Header('설정', onBack: () => s.go('home')),
      Expanded(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(22, 24, 22, 40),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            _card([
              _row('알림 받기',
                  sub: '모임 초대와 웹툰 완성 소식을 알려드려요',
                  trailing: Switch(
                      value: s.notificationsOn,
                      activeColor: Colors.white,
                      activeTrackColor: C.purple,
                      onChanged: (v) async {
                        if (v && !await ensureConsent(context, s, 'notification')) return;
                        s.update(() => s.notificationsOn = v);
                      })),
              _row('이름 변경', sub: s.displayName, onTap: () => _rename(context, s)),
              _row('로그아웃', danger: true, last: true, onTap: () => _logout(context, s)),
            ]),
          ]),
        ),
      ),
    ]);
  }
}
