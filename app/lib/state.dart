import 'dart:async';
import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'data.dart';

class AppState extends ChangeNotifier {
  String screen = 'splash';
  String name = '';
  bool agreed = false;
  ImageProvider? profilePhoto;
  String friendQuery = '';
  String requestState = 'none'; // none | sent | friend
  bool incoming = true;
  bool acceptedIncoming = false;
  String groupName = '';
  List<String> groupFriends = [];
  bool groupMade = false;
  bool groupAccepted = false;
  bool notificationsOn = true;
  final Set<String> optIn = {}; // camera | photo | notification
  final List<String> _history = [];
  Map<String, ImageProvider> groupImages = {};
  String selectedGroupId = 'mangwon';
  String groupReturnScreen = 'home';
  String createGroupReturnScreen = 'home';
  List<String> participants = ['soyeon', 'minji'];
  List<String> consents = ['me'];
  int durationLimit = 300;
  String recordState = 'ready';
  int seconds = 0;
  bool finishModal = false;
  bool redoModal = false;
  bool playing = false;
  int playTime = 0;
  Map<String, String> assignments = {};
  int? selectedScene;
  int selectedStyle = 0;
  List<String> panelTexts = panelData.map((p) => p.text).toList();
  List<String> panelPeople = panelData.map((p) => p.who).toList();
  int editingPanel = 0;
  bool savedNew = false;
  bool deleteModal = false;
  List<String> deletedEpisodes = [];
  String selectedArchiveBookId = 'mangwon';
  int selectedEpisodeNo = 3;
  String toast = '';
  String archiveQuery = '';
  String readerBack = 'episodes';
  Map<String, List<String>> extraMembers = {};
  Map<String, String> nicknames = {};
  List<String> removedFriends = [];
  String nick(Friend f) => nicknames[f.id] ?? f.name;
  List<String> membersOf(String gid) => [
        ...(gid == 'created' ? groupFriends : (groupBase[gid] ?? <String>[])),
        ...(extraMembers[gid] ?? [])
      ];
  GroupSummary? duplicateGroup() {
    final sel = groupFriends.toSet();
    if (sel.isEmpty) return null;
    for (final g in homeGroups) {
      if (g.id == 'created') continue;
      final m = membersOf(g.id).toSet();
      if (m.length == sel.length && m.containsAll(sel)) return g;
    }
    return null;
  }
  bool aiError = false;

  Timer? _splash, _rec, _play, _auto, _toast;

  AppState() {
    _splash = Timer(const Duration(milliseconds: 1800), () async {
      final p = await SharedPreferences.getInstance();
      final s = p.getString('episo-profile');
      if (s != null && s.isNotEmpty) {
        name = s;
        go('home');
      } else {
        go('terms');
      }
    });
  }

  void update(VoidCallback f) {
    f();
    notifyListeners();
  }

  String get displayName => name.trim().isEmpty ? '정하은' : name.trim();
  List<Friend> get visibleFriends =>
      [
        ...friends,
        if (acceptedIncoming) incomingFriend,
        if (requestState == 'friend') yuna
      ].where((f) => !removedFriends.contains(f.id)).toList();
  List<String> get speakerIds =>
      ['A', 'B', 'C', 'D'].sublist(0, participants.length + 1);
  bool get allSpeakersAssigned =>
      speakerIds.every((s) => assignments[s] != null);
  BookDetail get activeArchiveBook => selectedArchiveBookId == 'created'
      ? BookDetail(groupName.trim().isEmpty ? '새로운 모임' : groupName.trim(), const ['앞으로 쌓일', '우리의 이야기'], groupFriends.length + 1, 2)
      : archiveBookDetails[selectedArchiveBookId]!;
  bool get fullConsent => participants.every((id) => consents.contains(id));

  List<Episode> get episodes {
    final mangwon = savedNew
        ? [
            const Episode(4, '비 오는 날의 우산 작전', '오늘', Color(0xFFE8FF79)),
            ...baseEpisodes
          ]
        : baseEpisodes;
    final list = selectedArchiveBookId == 'created'
        ? <Episode>[]
        : selectedArchiveBookId == 'mangwon'
        ? mangwon
        : selectedArchiveBookId == 'hangang'
            ? hangangEpisodes
            : lunchEpisodes;
    return list
        .where((e) => !deletedEpisodes.contains('$selectedArchiveBookId-${e.no}'))
        .toList();
  }

  Episode get selectedEpisode {
    final l = episodes;
    return l.firstWhere((e) => e.no == selectedEpisodeNo,
        orElse: () => l.isNotEmpty ? l.first : baseEpisodes.first);
  }

  List<GroupSummary> get homeGroups => [
        const GroupSummary('mangwon', '망원동 삼총사', 3, 'users', Color(0xFFEEE5FF), true),
        const GroupSummary('hangang', '한강 산책부', 4, 'spark', Color(0xFFEFFFB2), false),
        const GroupSummary('lunch', '점심 원정대', 4, 'clock', Color(0xFFFFF2A8), false),
        if (groupMade)
          GroupSummary('created', groupName.isEmpty ? '새로운 모임' : groupName,
              groupFriends.length + 1, 'users', const Color(0xFFFFE8EF), false),
      ];
  GroupSummary get activeGroup => homeGroups.firstWhere(
      (g) => g.id == selectedGroupId,
      orElse: () => homeGroups.first);
  bool get isCreatedGroup => groupMade && selectedGroupId == 'created';
  String get invitedGroupFriendNames => friends
      .where((f) => groupFriends.contains(f.id))
      .map((f) => f.name)
      .join(', ');

  void navBack(VoidCallback fallback) {
    if (screen == 'reader' && _fromSaved) {
      fallback();
      return;
    }
    final skip = <String>{'analysis', 'generation', 'recording', 'record', 'saved', 'splash', 'profile', 'terms'};
    if (screen == 'review') skip.addAll(['participants', 'consent', 'duration']);
    while (_history.isNotEmpty) {
      final p = _history.removeLast();
      if (skip.contains(p) || p == screen) continue;
      _back = true;
      go(p);
      return;
    }
    fallback();
  }

  bool _back = false;
  bool _fromSaved = false;

  void go(String s) {
    if (!_back && s == 'episodes' && screen == 'reader') {
      // 웹툰에서 '목록'으로 돌아올 때: 이전 목록 기록을 접어서 뒤로가기가 보관함으로 가게 한다.
      final i = _history.lastIndexOf('episodes');
      if (i >= 0) {
        _history.removeRange(i, _history.length);
      } else {
        _history
          ..clear()
          ..add('archive');
      }
    } else if (!_back && s != screen) {
      if (s == 'home' || s == 'friends' || s == 'archive') {
        _history.clear();
      } else {
        _history.add(screen);
      }
    }
    _back = false;
    _fromSaved = screen == 'saved' && s == 'reader';
    aiError = false;
    screen = s;
    _auto?.cancel();
    if (s == 'analysis') {
      _auto = Timer(const Duration(milliseconds: 2600), () {
        if (screen == 'analysis' && !aiError) go('speakers');
      });
    } else if (s == 'generation') {
      _auto = Timer(const Duration(milliseconds: 3200), () {
        if (screen == 'generation' && !aiError) go('result');
      });
    }
    notifyListeners();
  }

  void openGroup(String id) {
    selectedGroupId = id;
    groupReturnScreen = screen == 'groupList' ? 'groupList' : 'home';
    go('group');
  }

  void openCreateGroup(String returnTo) {
    createGroupReturnScreen = returnTo;
    go('createGroup');
  }

  void openArchiveBook(String id) {
    selectedArchiveBookId = id;
    selectedEpisodeNo =
        id == 'mangwon' ? (savedNew ? 4 : 3) : id == 'hangang' ? 2 : 5;
    go('episodes');
  }

  void showToast(String t) {
    toast = t;
    _toast?.cancel();
    _toast = Timer(const Duration(milliseconds: 2400), () {
      toast = '';
      notifyListeners();
    });
    notifyListeners();
  }

  void toggleIn(List<String> list, String id) {
    list.contains(id) ? list.remove(id) : list.add(id);
    notifyListeners();
  }

  void assignSpeaker(String speaker, String personId) {
    final prev = assignments[speaker];
    String? prevSpeaker;
    assignments.forEach((k, v) {
      if (k != speaker && v == personId) prevSpeaker = k;
    });
    assignments[speaker] = personId;
    if (prevSpeaker != null) {
      if (prev != null) {
        assignments[prevSpeaker!] = prev;
      } else {
        assignments.remove(prevSpeaker);
      }
    }
    notifyListeners();
  }

  // ---- 녹음 (UI 목업: 타이머 기반) ----
  void startRecording() {
    recordState = 'recording';
    _rec?.cancel();
    _rec = Timer.periodic(const Duration(seconds: 1), (_) {
      if (seconds + 1 >= durationLimit) {
        seconds = durationLimit;
        stopTimer();
        recordState = 'ready';
        go('review');
        return;
      }
      seconds++;
      notifyListeners();
    });
    notifyListeners();
  }

  void pauseRecording() {
    stopTimer();
    recordState = 'paused';
    notifyListeners();
  }

  void stopTimer() {
    _rec?.cancel();
  }

  void finishRecording() {
    stopTimer();
    if (seconds < 20) seconds = 72;
    recordState = 'ready';
    finishModal = false;
    go('review');
  }

  void togglePlay() {
    playing = !playing;
    _play?.cancel();
    if (playing) {
      _play = Timer.periodic(const Duration(seconds: 1), (_) {
        playTime = playTime >= (seconds > 72 ? seconds : 72) ? 0 : playTime + 1;
        notifyListeners();
      });
    }
    notifyListeners();
  }

  void saveComic() {
    savedNew = true;
    go('saved');
  }

  Future<void> saveProfile() async {
    final p = await SharedPreferences.getInstance();
    await p.setString('episo-profile', displayName);
  }
}
