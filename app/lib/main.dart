import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'state.dart';
import 'theme.dart';
import 'widgets.dart';
import 'screens/part1.dart';
import 'screens/part2.dart';
import 'screens/part3.dart';
import 'screens/part4.dart';
import 'screens/part5.dart';
import 'screens/part6.dart';
import 'screens/part7.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  SystemChrome.setSystemUIOverlayStyle(const SystemUiOverlayStyle(statusBarColor: Colors.transparent));
  runApp(const EpisoApp());
}

class EpisoApp extends StatefulWidget {
  const EpisoApp({super.key});
  @override
  State<EpisoApp> createState() => _EpisoAppState();
}

class _EpisoAppState extends State<EpisoApp> {
  final state = AppState();
  @override
  Widget build(BuildContext context) => MaterialApp(
        debugShowCheckedModeBanner: false,
        title: 'EPISO',
        theme: ThemeData(useMaterial3: true, fontFamily: 'TmoneyRound', scaffoldBackgroundColor: C.outer, colorScheme: ColorScheme.fromSeed(seedColor: C.purple)),
        home: AppScope(state: state, child: const Shell()),
      );
}

class Shell extends StatelessWidget {
  const Shell({super.key});

  Widget _body(String sc) {
    switch (sc) {
      case 'splash': return const SplashScreen();
      case 'profile': return const ProfileScreen();
      case 'home': return const HomeScreen();
      case 'groupList': return const GroupListScreen();
      case 'friends': return const FriendsScreen();
      case 'recordGroup': return const RecordGroupScreen();
      case 'archive': return const ArchiveScreen();
      case 'createGroup': return const CreateGroupScreen2();
      case 'terms': return const TermsScreen();
      case 'qrInvite': return const QrInviteScreen();
      case 'qrScan': return const QrScanScreen();
      case 'group': return const GroupScreen();
      case 'participants': return const ParticipantsScreen();
      case 'consent': return const ConsentScreen();
      case 'duration': return const DurationScreen();
      case 'record':
      case 'recording': return const RecordScreen();
      case 'review': return const ReviewScreen();
      case 'analysis': return const LoadingScreen(false);
      case 'speakers': return const SpeakersScreen();
      case 'scenes': return const ScenesScreen();
      case 'styles': return const StylesScreen();
      case 'frame': return const FrameScreen();
      case 'generation': return const LoadingScreen(true);
      case 'result': return const ResultScreen();
      case 'edit': return const EditScreen();
      case 'saved': return const SavedScreen();
      case 'episodes': return const EpisodesScreen();
      case 'reader': return const ReaderScreen();
      case 'settings': return const SettingsScreen();
    }
    return const SizedBox();
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final sc = s.screen;
    final withNav = sc == 'home' || sc == 'groupList' || sc == 'archive';
    final secondary = sc != 'home' && sc != 'archive' && sc != 'generation' && sc != 'qrScan';
    // 밝은 화면들은 오른쪽 위에 노란 빛이 번지는 배경 (Figma)
    final glowScreen = const {'profile', 'groupList', 'recordGroup', 'friends', 'createGroup', 'participants', 'review', 'speakers', 'scenes', 'styles', 'episodes', 'reader', 'result', 'edit'}.contains(sc);
    String? bg;
    if (sc == 'archive' || sc == 'duration') bg = 'assets/images/episo-archive-background.png';
    if (sc == 'saved') bg = 'assets/images/episo-saved-background.png';
    BoxDecoration deco;
    if (bg != null) {
      deco = BoxDecoration(color: C.background, image: DecorationImage(image: AssetImage(bg), fit: BoxFit.cover));
    } else if (secondary && sc != 'splash') {
      deco = BoxDecoration(
          gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: glowScreen ? const [Color(0xFFF2EDFF), Color(0xFFE9F0FF), Color(0xFFFFF4DE)] : const [Color(0xFFF4EFFF), Color(0xFFEEF5FF), Color(0xFFFFF8E8)],
              stops: glowScreen ? const [0, 0.4, 1] : const [0, 0.48, 1]));
    } else {
      deco = const BoxDecoration(color: C.background);
    }
    return Scaffold(
      backgroundColor: C.outer,
      body: Center(
        child: SizedBox(
          width: MediaQuery.of(context).size.width < 430 ? MediaQuery.of(context).size.width : 430,
          height: MediaQuery.of(context).size.height,
          child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 430, minWidth: 0),
          child: ClipRect(
            child: Container(
              decoration: deco,
              child: Stack(children: [
                if (glowScreen)
                  Positioned(
                      right: -70,
                      top: 10,
                      child: IgnorePointer(
                          child: Container(
                              width: 300,
                              height: 300,
                              decoration: const BoxDecoration(
                                  shape: BoxShape.circle,
                                  gradient: RadialGradient(colors: [Color(0xA6FFEFA8), Color(0x00FFEFA8)]))))),
                Positioned.fill(
                    child: AnimatedSwitcher(
                        duration: const Duration(milliseconds: 320),
                        switchInCurve: Curves.easeOutCubic,
                        switchOutCurve: Curves.easeIn,
                        transitionBuilder: (w, a) => FadeTransition(
                            opacity: a,
                            child: SlideTransition(position: Tween(begin: const Offset(0.04, 0), end: Offset.zero).animate(a), child: w)),
                        layoutBuilder: (cur, prev) => Stack(fit: StackFit.expand, children: [...prev, if (cur != null) cur]),
                        child: KeyedSubtree(key: ValueKey(sc == 'recording' ? 'record' : sc), child: SizedBox.expand(child: _body(sc))))),
                if (withNav) Positioned(left: 0, right: 0, bottom: 0, child: BottomNav(sc, s.go)),
                if (s.toast.isNotEmpty)
                  Positioned(left: 0, right: 0, bottom: withNav ? 108 : 40, child: Center(child: Toast(s.toast))),
              ]),
            ),
          ),
        ),
        ),
      ),
    );
  }
}
