import 'package:flutter/material.dart';
import '../data.dart';
import '../dialogs.dart';
import '../icons.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets.dart';
import 'part1.dart';
import 'part4.dart';

const _covers = ['blue-hills', 'pink-hills', 'star-meadow'];

class SavedScreen extends StatelessWidget {
  const SavedScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final top = topInset(context);
    return Stack(children: [
      Positioned(
          left: -0.28 * 430, top: 0, bottom: 0, width: 1.56 * 430,
          child: Align(alignment: const Alignment(0, 0.0), child: Opacity(opacity: 0.38, child: Image.asset(asset('generation-loading/edge-clouds.png'), fit: BoxFit.fitWidth)))),
      Positioned(
          left: -0.17 * 430, bottom: -30, width: 1.34 * 430,
          child: Opacity(opacity: 0.34, child: Image.asset(asset('generation-loading/front-clouds.png'), fit: BoxFit.fitWidth))),
      SingleChildScrollView(
        child: ConstrainedBox(
          constraints: BoxConstraints(minHeight: MediaQuery.of(context).size.height),
          child: Padding(
            padding: EdgeInsets.fromLTRB(28, top + 46, 28, 38),
            child: Column(children: [
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                decoration: BoxDecoration(color: const Color(0xFFFFF2A8), borderRadius: BorderRadius.circular(99)),
                child: Text('네 번째 에피소드', style: noto(10, w: FontWeight.w800, color: const Color(0xFF705C22))),
              ),
              const SizedBox(height: 17),
              Text('소중한 이야기를\n책에 담았어요', textAlign: TextAlign.center, style: noto(27, w: FontWeight.w700, height: 1.4, ls: -0.8)),
              const SizedBox(height: 13),
              Text('망원동 삼총사 모두의 보관함에\n새 웹툰이 자동으로 공유됐어요.', textAlign: TextAlign.center, style: noto(12, color: C.muted, height: 1.7)),
              Container(
                width: 200, height: 214, margin: const EdgeInsets.only(top: 34),
                child: const BookObject('blue-hills', 'white'),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(0, 18, 0, 24),
                child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                  for (final f in (s.online ? s.membersOf(s.selectedArchiveBookId).take(3).map(s.friendById).toList() : friends))
                    Padding(
                      padding: const EdgeInsets.only(left: 0),
                      child: Transform.translate(
                        offset: const Offset(-2.5, 0),
                        child: Stack(children: [
                          Avatar(f.name, color: f.color, photoUrl: f.photoUrl, size: 40),
                          Positioned(
                              right: -1, bottom: 0,
                              child: Container(
                                  width: 15, height: 15,
                                  decoration: BoxDecoration(color: C.green, shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 2)),
                                  child: const Ico('check', size: 9, color: Colors.white))),
                        ]),
                      ),
                    ),
                ]),
              ),
              SizedBox(height: MediaQuery.of(context).size.height > 740 ? 40 : 0),
              Btn('저장된 웹툰 보기', onTap: () {
                s.update(() {
                  s.selectedArchiveBookId = 'mangwon';
                  s.selectedEpisodeNo = 4;
                  s.readerBack = 'episodes';
                });
                s.go('reader');
              }),
              const SizedBox(height: 9),
              Btn('보관함으로 가기',
                  kind: BtnKind.secondary,
                  bg: const Color(0xFFFFF2A8),
                  fg: const Color(0xFF594C28),
                  border: const Color(0xFFEBD878),
                  onTap: () => s.go('archive')),
            ]),
          ),
        ),
      ),
    ]);
  }
}

class EpisodesScreen extends StatefulWidget {
  const EpisodesScreen({super.key});
  @override
  State<EpisodesScreen> createState() => _EpisodesState();
}

class _EpisodesState extends State<EpisodesScreen> {
  bool editing = false;

  void _confirmDelete(AppState s, Episode ep) => episoDialog(context,
      tail: false,
      title: '내 보관함에서 삭제할까요?',
      body: '${ep.no}화 ${ep.title}\n다른 모임원의 보관함에는 영향을 주지 않아요. 에피소드 번호도 그대로 유지돼요.',
      actions: [
        dlgBtn(context, '삭제', () {
          Navigator.pop(context);
          if (s.online && ep.id != null) {
            s.deleteServerEpisode(ep.id!);
            return;
          }
          s.update(() => s.deletedEpisodes.add('${s.selectedArchiveBookId}-${ep.no}'));
          s.showToast('내 보관함에서 삭제했어요');
        }, danger: true),
        dlgBtn(context, '취소', () => Navigator.pop(context), primary: false),
      ]);

  /// 에피소드 미리보기는 웹툰 안쪽과 같은 그림체(선택한 스타일)의 그림으로 보여 준다.
  Widget _thumb(AppState s, int no) {
    final st = s.online ? s.sEpisodes[s.selectedArchiveBookId]?.where((e) => e.no == no).toList() : null;
    if (st != null && st.isNotEmpty) {
      final i = AppState.styleKeys.indexOf(st.first.styleKey);
      if (i >= 0) return ClipRRect(borderRadius: BorderRadius.circular(16), child: Image.asset(asset(comicStyles[i].image), width: 108, height: 76, fit: BoxFit.cover));
    }
    const aligns = [Alignment(0, 0), Alignment(-0.44, 0), Alignment(0.44, 0), Alignment(0, 0.36)];
    return ClipRRect(
        borderRadius: BorderRadius.circular(16),
        child: Image.asset(asset(comicStyles[s.selectedStyle].image),
            width: 108, height: 76, fit: BoxFit.cover, alignment: aligns[(no - 1) % 4]));
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final b = s.activeArchiveBook;
    final eps = s.episodes;
    return Column(children: [
      Header(b.name,
          transparent: true,
          titleColor: const Color(0xFF3E3152),
          onBack: () => s.go('archive'),
          right: editing
              ? Tap(
                  onTap: () => setState(() => editing = false),
                  child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 10),
                      child: Text('완료', style: noto(13, w: FontWeight.w800, color: C.purpleDark))))
              : Builder(
                  builder: (bc) => IconBtn('more',
                      onTap: () => showBubble(
                          bc,
                          (c) => bubbleItem(c, '에피소드 삭제', () => setState(() => editing = true), danger: true),
                          width: 160)))),
      Expanded(
        child: SingleChildScrollView(
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Container(
              constraints: const BoxConstraints(minHeight: 205),
              decoration: BoxDecoration(
                color: C.purple,
                image: DecorationImage(image: AssetImage(asset('archive-covers/${_covers[b.coverIndex]}.png')), fit: BoxFit.cover),
              ),
              child: Stack(children: [
                const Positioned.fill(
                    child: DecoratedBox(
                        decoration: BoxDecoration(
                            gradient: LinearGradient(
                                begin: Alignment(-0.98, -0.17), end: Alignment(0.98, 0.17),
                                colors: [Color(0xF2FCF9FF), Color(0xCCEDE5FF), Color(0x80FFFAE1)],
                                stops: [0, 0.6, 1])))),
                Padding(
                  padding: const EdgeInsets.fromLTRB(24, 30, 24, 22),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('우 리 의  만 화 책', style: noto(10, w: FontWeight.w800, color: const Color(0xFF4D3A63), ls: 1.2)),
                const SizedBox(height: 18),
                Text('${b.headline[0]}\n${b.headline[1]}', style: noto(28, height: 1.3, ls: -1.1, color: const Color(0xFF4D3A63))),
                const SizedBox(height: 20),
                Builder(builder: (_) {
                  // 4명 이상인 모임은 나 + 친구, 3명 모임(망원동)은 친구 세 명을 보여준다. (시안 기준)
                  final n = b.memberCount.clamp(1, 4);
                  final people = <(String, Color, ImageProvider?)>[
                    if (n != 3) (s.displayName, const Color(0xFFDDCCFA), s.profilePhoto),
                    if (s.online)
                      for (final id in s.membersOf(s.selectedArchiveBookId).take(3)) (s.friendById(id).name, s.friendById(id).color, s.photoOf(s.friendById(id)))
                    else
                      for (final f in friends.take(n == 3 ? 3 : n - 1)) (f.name, f.color, null),
                  ];
                  return Row(children: [
                    for (var i = 0; i < people.length; i++)
                      Transform.translate(offset: Offset(-8.0 * i, 0), child: Avatar(people[i].$1, color: people[i].$2, image: people[i].$3, size: 38)),
                    Transform.translate(
                        offset: Offset(-8.0 * (people.length - 1) + 10, 0),
                        child: Text('${b.memberCount}명의 이야기', style: noto(10, color: const Color(0xFF675778)))),
                  ]);
                }),
              ])),
              ]),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(22, 22, 22, 8),
              child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                Text('차례', style: noto(11, w: FontWeight.w800, color: C.purpleDark)),
                Text('${eps.length}개의 에피소드', style: noto(11, w: FontWeight.w800, color: const Color(0xFF6F6580))),
              ]),
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 22),
              child: Column(children: [
                for (final ep in eps)
                  Tap(
                    onTap: () {
                      if (editing) {
                        _confirmDelete(s, ep);
                        return;
                      }
                      s.update(() {
                        s.selectedEpisodeNo = ep.no;
                        s.readerBack = 'episodes';
                      });
                      s.go('reader');
                    },
                    child: Container(
                      constraints: const BoxConstraints(minHeight: 96),
                      margin: const EdgeInsets.only(bottom: 14),
                      padding: EdgeInsets.fromLTRB(12, 12, 20, 12),
                      decoration: BoxDecoration(
                          color: Colors.white.withOpacity(0.82),
                          borderRadius: BorderRadius.circular(28),
                          border: Border.all(color: const Color(0xFFDCD3EA)),
                          boxShadow: [BoxShadow(color: const Color(0xFF533E71).withOpacity(0.05), blurRadius: 16, offset: const Offset(0, 6))]),
                      child: Row(children: [
                        _thumb(s, ep.no),
                          const SizedBox(width: 14),
                        Expanded(
                          child: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text('${ep.no.toString().padLeft(2, '0')}화', style: noto(11, w: FontWeight.w800, color: C.purpleDark)),
                            const SizedBox(height: 5),
                            Text(ep.title, style: noto(16, color: const Color(0xFF2D2640))),
                            const SizedBox(height: 5),
                            Text(ep.date, style: noto(11, color: C.muted)),
                          ]),
                        ),
                        const SizedBox(width: 16),
                        editing
                            ? const Ico('trash', size: 22, color: C.red)
                            : const Ico('chevron', size: 24, color: Color(0xFF2D2640)),
                      ]),
                    ),
                  ),
              ]),
            ),
            if (eps.isEmpty)
              Padding(
                padding: const EdgeInsets.all(40),
                child: Column(children: [
                  const Ico('book', size: 30, color: C.purpleDark),
                  const SizedBox(height: 14),
                  Text('아직 남은 에피소드가 없어요', style: noto(15, w: FontWeight.w700)),
                  const SizedBox(height: 6),
                  Text('새로운 대화를 웹툰으로 만들어 보세요.', style: noto(12, color: C.muted)),
                ]),
              ),
            const SizedBox(height: 32),
          ]),
        ),
      ),
    ]);
  }
}

class ReaderScreen extends StatelessWidget {
  const ReaderScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final ep = s.selectedEpisode;
    return Stack(children: [
      Column(children: [
        Header('${ep.no}화',
            transparent: true,
            titleColor: const Color(0xFF3E3152),
            onBack: () => s.go(s.readerBack),
            right: IconBtn('trash', color: const Color(0xFF654991), onTap: () => s.update(() => s.deleteModal = true))),
        Expanded(
          child: Container(
            color: Colors.transparent,
            child: SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(18, 0, 18, 35),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Container(
                  margin: const EdgeInsets.fromLTRB(0, 8, 0, 22),
                  padding: const EdgeInsets.fromLTRB(16, 22, 16, 20),
                  decoration: BoxDecoration(
                      color: Colors.white.withOpacity(0.82),
                      borderRadius: BorderRadius.circular(32),
                      border: Border.all(color: const Color(0xFFDCD3EA))),
                  child: Column(children: [
                    Text('${s.activeArchiveBook.name} · ${ep.no}화', style: noto(11, w: FontWeight.w800, color: C.purpleDark)),
                    const SizedBox(height: 10),
                    Text(ep.title, textAlign: TextAlign.center, style: noto(26, color: const Color(0xFF2D2640), ls: -0.8)),
                    const SizedBox(height: 8),
                    Text('${ep.date} · ${comicStyles[s.selectedStyle].name}', style: noto(11, color: C.muted)),
                  ]),
                ),
                comicGrid(s, h: 245, radius: 28, vertical: s.savedNew && s.selectedArchiveBookId == 'mangwon' && ep.no == 4 && s.frameShape == 'vertical'),
                Padding(
                  padding: const EdgeInsets.fromLTRB(0, 35, 0, 30),
                  child: Column(children: [
                    Text('이 야 기  끝', style: noto(10, w: FontWeight.w800, color: C.purpleDark, ls: 1.2)),
                    Container(width: 35, height: 2, margin: const EdgeInsets.symmetric(vertical: 13), color: C.yellow),
                    Text('그날의 웃음은 이렇게\n한 페이지가 되었어요.', textAlign: TextAlign.center, style: noto(13, color: C.muted, height: 1.7)),
                  ]),
                ),
                Tap(
                  onTap: () => s.go(s.readerBack == 'home' ? 'archive' : 'episodes'),
                  child: Container(
                    height: 60,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                        color: const Color(0xFFFFEEA8),
                        borderRadius: BorderRadius.circular(22),
                        border: Border.all(color: const Color(0xFFF0D97C))),
                    child: Text('목록으로 돌아가기', style: noto(15, w: FontWeight.w800, color: const Color(0xFF4A3A22))),
                  ),
                ),
              ]),
            ),
          ),
        ),
      ]),
      if (s.deleteModal)
        EpisoModal(
          title: '내 보관함에서 삭제할까요?',
          body: '다른 모임원의 보관함에는 영향을 주지 않아요. 에피소드 번호도 그대로 유지돼요.',
          danger: true,
          mascot: true,
          cancel: () => s.update(() => s.deleteModal = false),
          confirm: () async {
            if (s.online && ep.id != null) {
              s.update(() => s.deleteModal = false);
              await s.deleteServerEpisode(ep.id!);
              s.go('episodes');
              return;
            }
            s.update(() {
              s.deletedEpisodes.add('${s.selectedArchiveBookId}-${ep.no}');
              s.deleteModal = false;
            });
            s.showToast('내 보관함에서 삭제했어요');
            s.go('episodes');
          },
        ),
    ]);
  }
}
