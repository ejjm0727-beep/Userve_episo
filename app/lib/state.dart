import 'dart:async';
import 'dart:io' show File;
import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';
import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'data.dart';
import 'data/account_api.dart';
import 'data/api_client.dart';
import 'data/session_api.dart';
import 'data/social_api.dart';

class AppState extends ChangeNotifier {
  String screen = 'splash';
  String name = '';
  bool agreed = false;
  ImageProvider? profilePhoto;
  String? profilePhotoPath; // 방금 고른 사진 파일 (서버 업로드용)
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
  String? frameShape; // vertical | grid
  final Map<String, List<String>> groupMessages = {};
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

  // ── 서버 모드: 로그인에 성공하면 true. 이때 친구·모임은 서버 값을 쓰고, 아니면 데모 데이터를 쓴다.
  bool online = false;
  String myId = '';
  List<Friend> sFriends = [];
  List<FriendRequest> sIncoming = [];
  List<GroupSummary> sGroups = [];
  final Map<String, Friend> sUsers = {}; // user_id → 사람 (친구, 모임 멤버, 검색 결과)
  final Map<String, List<String>> sMembers = {}; // 모임 id → 나를 뺀 멤버 user_id
  final Map<String, GroupDetail> sDetails = {};
  final Map<String, List<String>> sJoined = {}; // 모임 id → 나를 뺀 '참여 중' 멤버 (녹음 참여자 후보)
  List<String> joinedOf(String gid) => sJoined[gid] ?? <String>[];
  UserSearchResult? searchResult;
  bool _loadingSocial = false;
  bool _reloadSocial = false;
  String qrGroupId = ''; // QR 초대를 띄울 모임

  /// 사람 한 명 (친구가 아니어도 모임 멤버면 찾을 수 있다)
  Friend friendById(String id) {
    if (online) return sUsers[id] ?? Friend(id, '알 수 없음', '', colorForUser(id), '?');
    return allFriends.firstWhere((x) => x.id == id);
  }

  /// 친구·모임 목록을 서버에서 다시 받는다. 화면이 겹쳐 불러도 한 번에 하나만 돈다.
  Future<void> loadSocial() async {
    if (!online) return;
    if (_loadingSocial) {
      _reloadSocial = true; // 도는 중에 또 불렸으면 끝난 뒤 한 번 더
      return;
    }
    _loadingSocial = true;
    try {
      final fr = await SocialApi.friends();
      final inc = await SocialApi.incomingRequests();
      final gs = await SocialApi.groups();
      final details = await Future.wait([for (final g in gs) SocialApi.group(g.id)]);
      sFriends = fr.friends;
      sIncoming = inc;
      sGroups = gs;
      nicknames
        ..removeWhere((k, _) => !fr.nicknames.containsKey(k) && sUsers.containsKey(k))
        ..addAll(fr.nicknames);
      for (final f in [...fr.friends, for (final r in inc) r.user]) {
        sUsers[f.id] = f;
      }
      for (final d in details) {
        sDetails[d.id] = d;
        sMembers[d.id] = [for (final m in d.members) if (m.userId != myId) m.userId];
        sJoined[d.id] = [for (final m in d.members) if (m.userId != myId && m.status == 'joined') m.userId];
        for (final m in d.members) {
          if (m.userId == myId || sUsers.containsKey(m.userId)) continue;
          sUsers[m.userId] = Friend(m.userId, m.name.isEmpty ? '이름 없음' : m.name, '', colorForUser(m.userId),
              m.name.isEmpty ? '?' : m.name.substring(0, 1));
        }
      }
      notifyListeners();
    } on ApiException catch (e) {
      showToast(e.message);
    } finally {
      _loadingSocial = false;
      if (_reloadSocial) {
        _reloadSocial = false;
        loadSocial();
      }
    }
  }

  /// 서버에 요청을 보내고 성공하면 알림 후 친구·모임을 다시 받는다. 실패하면 서버 문구를 알림으로 띄운다.
  Future<bool> serverDo(Future<void> Function() f, {String? ok, bool reload = true}) async {
    try {
      await f();
      if (ok != null) showToast(ok);
      if (reload) await loadSocial();
      return true;
    } on ApiException catch (e) {
      showToast(e.message);
      return false;
    }
  }

  Timer? _searchTimer;

  /// 친구 찾기: 핸들이 정확히 일치하는 사람을 서버에서 찾는다 (입력을 멈추고 0.4초 뒤).
  void searchHandle(String q) {
    _searchTimer?.cancel();
    final t = q.trim();
    if (!online || t.length < 2) {
      if (searchResult != null) {
        searchResult = null;
        notifyListeners();
      }
      return;
    }
    _searchTimer = Timer(const Duration(milliseconds: 400), () async {
      try {
        final r = await SocialApi.search(t);
        if (r != null) sUsers[r.user.id] = r.user;
        searchResult = r;
        notifyListeners();
      } on ApiException catch (e) {
        showToast(e.message);
      }
    });
  }

  /// 모임 한 곳의 멤버를 다시 받는다 (QR 참여 현황용).
  Future<void> refreshGroup(String gid) async {
    if (!online) return;
    try {
      final d = await SocialApi.group(gid);
      sDetails[d.id] = d;
      sMembers[d.id] = [for (final m in d.members) if (m.userId != myId) m.userId];
      sJoined[d.id] = [for (final m in d.members) if (m.userId != myId && m.status == 'joined') m.userId];
      for (final m in d.members) {
        if (m.userId == myId || sUsers.containsKey(m.userId)) continue;
        sUsers[m.userId] = Friend(m.userId, m.name.isEmpty ? '이름 없음' : m.name, '', colorForUser(m.userId), m.name.isEmpty ? '?' : m.name.substring(0, 1));
      }
      notifyListeners();
    } on ApiException {
      // 다음 새로고침에서 다시 시도
    }
  }

  /// 새 모임을 서버에 만든다. 성공하면 새 모임 id, 실패하면 알림을 띄우고 `null`.
  Future<String?> createServerGroup() async {
    try {
      final r = await SocialApi.createGroup(groupName.trim(), groupFriends);
      await loadSocial();
      return r.group.id;
    } on ApiException catch (e) {
      showToast(e.message);
      return null;
    }
  }

  /// 서버 사진 주소를 화면에 쓸 수 있는 이미지로 (토큰 헤더 포함)
  ImageProvider? photoOf(Friend f) {
    final u = f.photoUrl;
    if (!online || u == null) return null;
    final api = ApiClient.instance;
    return NetworkImage(api.url(u), headers: api.authHeaders);
  }

  List<String> membersOf(String gid) => online
      ? (sMembers[gid] ?? <String>[])
      : [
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

  Timer? _rec, _play, _auto, _toast;

  AppState() {
    Timer(const Duration(milliseconds: 1800), () async {
      if (await _startWithServer()) return;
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

  /// 서버 주소가 설정돼 있으면 기기 계정으로 로그인하고 알맞은 첫 화면으로 보낸다.
  /// 서버를 쓰지 않거나 연결에 실패하면 `false`(예전처럼 기기에 저장된 이름으로 시작).
  Future<bool> _startWithServer() async {
    final api = ApiClient.instance;
    if (!api.enabled) return false;
    try {
      await api.ensureSignedIn();
      final me = await AccountApi.me();
      online = true;
      myId = (me['id'] ?? '') as String;
      applyMe(me);
      if (me['profile_completed'] == true) {
        go('home');
      } else {
        final ag = await AccountApi.agreements();
        go(ag.allRequiredAgreed ? 'profile' : 'terms');
      }
      return true;
    } on ApiException catch (e) {
      showToast(e.message);
      return false;
    }
  }

  /// `GET /v1/me` 응답을 앱 상태에 반영 (이름, 서버에 있는 프로필 사진)
  void applyMe(Map<String, dynamic> me) {
    final n = (me['display_name'] ?? '') as String;
    if (n.isNotEmpty) name = n;
    final url = me['photo_url'] as String?;
    if (url != null && profilePhoto == null) {
      final api = ApiClient.instance;
      profilePhoto = NetworkImage(api.url(url), headers: api.authHeaders);
    }
  }

  void update(VoidCallback f) {
    f();
    notifyListeners();
  }

  String get displayName => name.trim().isEmpty ? '정하은' : name.trim();
  List<Friend> get visibleFriends => online
      ? sFriends.where((f) => !removedFriends.contains(f.id)).toList()
      : [
        ...friends,
        if (acceptedIncoming) incomingFriend,
        if (requestState == 'friend') yuna
      ].where((f) => !removedFriends.contains(f.id)).toList();
  List<String> get speakerIds => online && sSpeakers.isNotEmpty
      ? [for (final sp in sSpeakers) sp.label]
      : ['A', 'B', 'C', 'D'].sublist(0, participants.length + 1);
  bool get allSpeakersAssigned =>
      speakerIds.every((s) => assignments[s] != null);
  BookDetail get activeArchiveBook => online
      ? _serverBook()
      : selectedArchiveBookId == 'created'
      ? BookDetail(groupName.trim().isEmpty ? '새로운 모임' : groupName.trim(), const ['앞으로 쌓일', '우리의 이야기'], groupFriends.length + 1, 2)
      : archiveBookDetails[selectedArchiveBookId]!;
  BookDetail _serverBook() {
    final i = sGroups.indexWhere((g) => g.id == selectedArchiveBookId);
    if (i < 0) return const BookDetail('모임', ['앞으로 쌓일', '우리의 이야기'], 1, 0);
    final g = sGroups[i];
    return BookDetail(g.name, g.headline.length >= 2 ? g.headline : const ['앞으로 쌓일', '우리의 이야기'], g.members, g.coverIndex);
  }

  bool get fullConsent => participants.every((id) => consents.contains(id));

  // ---- 보관함 (서버) ----
  final Map<String, List<EpisodeItem>> sEpisodes = {};

  Future<void> loadEpisodes(String gid) async {
    try {
      sEpisodes[gid] = await SessionApi.groupEpisodes(gid);
      notifyListeners();
    } on ApiException catch (e) {
      showToast(e.message);
    }
  }

  /// 읽기 화면용: 회차 상세(컷 그림·대사)를 받아 `episode` 에 담는다
  Future<void> loadEpisodeDetail(String id) async {
    try {
      episode = await SessionApi.episode(id);
      _syncPanels(episode!);
      selectedStyle = styleKeys.indexOf(episode!.styleKey).clamp(0, 2);
      notifyListeners();
    } on ApiException catch (e) {
      showToast(e.message);
    }
  }

  Future<void> deleteServerEpisode(String id) async {
    try {
      await SessionApi.deleteEpisode(id);
      showToast('내 보관함에서 삭제했어요');
    } on ApiException catch (e) {
      showToast(e.message);
    }
    await loadEpisodes(selectedArchiveBookId);
  }

  List<Episode> get episodes {
    if (online) {
      final accents = [for (final c in [0xFFE8FF79, 0xFFFFE6A8, 0xFFDCE5FF, 0xFFF5D8FF]) Color(c)];
      return [
        for (final e in sEpisodes[selectedArchiveBookId] ?? const <EpisodeItem>[])
          Episode(e.no, e.title, e.createdAt == null ? '' : '${e.createdAt!.toLocal().month}월 ${e.createdAt!.toLocal().day}일', accents[e.no % 4], id: e.id),
      ];
    }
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

  List<GroupSummary> get homeGroups => online
      ? sGroups
      : [
        const GroupSummary('mangwon', '망원동 삼총사', 3, 'users', Color(0xFFEEE5FF), true),
        const GroupSummary('hangang', '한강 산책부', 4, 'spark', Color(0xFFEFFFB2), false),
        const GroupSummary('lunch', '점심 원정대', 4, 'clock', Color(0xFFFFF2A8), false),
        if (groupMade)
          GroupSummary('created', groupName.isEmpty ? '새로운 모임' : groupName,
              groupFriends.length + 1, 'users', const Color(0xFFFFE8EF), false),
      ];
  GroupSummary get activeGroup => homeGroups.firstWhere(
      (g) => g.id == selectedGroupId,
      orElse: () => homeGroups.isNotEmpty ? homeGroups.first : const GroupSummary('none', '모임', 1, 'users', Color(0xFFEEE5FF), false));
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
      if (s == 'home' || s == 'groupList' || s == 'archive') {
        _history.clear();
      } else {
        _history.add(screen);
      }
    }
    _back = false;
    _fromSaved = screen == 'saved' && s == 'reader';
    aiError = false;
    screen = s;
    if (online && s == 'episodes') loadEpisodes(selectedArchiveBookId);
    if (online && s == 'reader' && selectedEpisode.id != null) loadEpisodeDetail(selectedEpisode.id!);
    if (online && const {'home', 'groupList', 'friends', 'recordGroup', 'archive', 'group', 'createGroup'}.contains(s)) loadSocial();
    _auto?.cancel();
    if (online && s == 'analysis') {
      startAnalysis();
    } else if (online && s == 'generation') {
      startGeneration();
    } else if (s == 'analysis') {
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

  // ---- 녹음 ----
  // 서버 모드에서는 `record` 로 m4a(AAC)를 실제로 녹음해 올린다. 서버가 없거나 웹이면 예전처럼 타이머 목업.
  final AudioRecorder _recorder = AudioRecorder();
  final AudioPlayer _audio = AudioPlayer();
  String sessionId = '';
  SessionInfo? session;
  String? recordedPath;
  bool _micOn = false; // 이번 녹음에서 마이크를 실제로 켰는지
  bool uploading = false;
  bool uploadFailed = false; // 업로드 실패: 녹음 확인 화면에서 "다시 올리기"

  /// 폰에 남은 녹음 파일 지우기 (원본은 서버에 올린 뒤 분석이 끝나면 앱에 둘 이유가 없다)
  Future<void> _deleteRecorded() async {
    final p = recordedPath;
    recordedPath = null;
    if (p == null || kIsWeb) return;
    try {
      final f = File(p);
      if (await f.exists()) await f.delete();
    } catch (_) {}
  }

  bool get _realRecording => online && !kIsWeb;

  /// 참여자 선택 완료: 서버에 녹음 세션을 만든다. 성공하면 true.
  Future<bool> createRecordingSession() async {
    if (!online) return true;
    try {
      if (sessionId.isNotEmpty) {
        try {
          await SessionApi.discard(sessionId); // 뒤로 갔다 다시 온 경우 이전 세션 정리
        } on ApiException {}
        sessionId = '';
      }
      final ids = participants.where((id) => joinedOf(selectedGroupId).contains(id)).toList();
      final info = await SessionApi.createSession(selectedGroupId, ids);
      sessionId = info.id;
      session = info;
      if (!info.ready) {
        final pending = [for (final p in info.participants) if (p.consent != 'agreed') p.name].join(', ');
        showToast('$pending님이 아직 녹음에 동의하지 않았어요');
        return false;
      }
      return true;
    } on ApiException catch (e) {
      showToast(e.message);
      return false;
    }
  }

  /// 녹음 시간(5분·10분)을 서버에 알린다.
  Future<bool> setRecordingDuration() async {
    if (!online) return true;
    try {
      await SessionApi.setDuration(sessionId, durationLimit);
      return true;
    } on ApiException catch (e) {
      showToast(e.message);
      return false;
    }
  }

  Future<void> startRecording() async {
    if (_realRecording && !_micOn && recordState != 'paused') {
      if (!await _recorder.hasPermission()) {
        showToast('마이크 권한이 필요해요. 설정에서 마이크를 허용해 주세요.');
        return;
      }
      try {
        await SessionApi.start(sessionId); // 전원 동의 전이면 409
        final dir = await getTemporaryDirectory();
        recordedPath = '${dir.path}/episo_${DateTime.now().millisecondsSinceEpoch}.m4a';
        await _recorder.start(const RecordConfig(encoder: AudioEncoder.aacLc, bitRate: 128000, sampleRate: 44100), path: recordedPath!);
        _micOn = true;
      } on ApiException catch (e) {
        showToast(e.message);
        return;
      } catch (_) {
        showToast('녹음을 시작하지 못했어요. 마이크를 확인해 주세요.');
        return;
      }
    } else if (_micOn && recordState == 'paused') {
      await _recorder.resume();
    }
    recordState = 'recording';
    _rec?.cancel();
    _rec = Timer.periodic(const Duration(seconds: 1), (_) {
      if (seconds + 1 >= durationLimit) {
        seconds = durationLimit;
        stopTimer();
        finishRecording();
        return;
      }
      seconds++;
      notifyListeners();
    });
    notifyListeners();
  }

  void pauseRecording() {
    stopTimer();
    if (_micOn) _recorder.pause();
    recordState = 'paused';
    notifyListeners();
  }

  void stopTimer() {
    _rec?.cancel();
  }

  /// 녹음을 마치고(서버 모드면 파일을 올린 뒤) 녹음 확인 화면으로 간다.
  Future<void> finishRecording() async {
    stopTimer();
    finishModal = false;
    recordState = 'ready';
    if (_micOn) {
      _micOn = false;
      try {
        final path = await _recorder.stop();
        if (path != null) recordedPath = path;
      } catch (_) {}
      await _upload();
    } else if (seconds < 20 && !online) {
      seconds = 72;
    }
    go('review');
  }

  /// 녹음 파일 올리기. 실패해도 파일은 폰에 남겨 두어 [retryUpload] 로 다시 올릴 수 있다.
  Future<void> _upload() async {
    uploading = true;
    uploadFailed = false;
    notifyListeners();
    try {
      await SessionApi.uploadRecording(sessionId, recordedPath!, seconds * 1000);
    } on ApiException catch (e) {
      uploadFailed = true;
      showToast(e.message); // 413(너무 큼) 등
    } catch (_) {
      uploadFailed = true;
      showToast('녹음 파일을 올리지 못했어요. 다시 올려 주세요.');
    } finally {
      uploading = false;
      notifyListeners();
    }
  }

  Future<void> retryUpload() async {
    if (recordedPath == null) return;
    await _upload();
  }

  /// 다시 녹음: 이전 세션을 폐기(원본도 삭제)하고 같은 참여자로 새 세션을 만든다.
  Future<void> redoRecording() async {
    redoModal = false;
    uploadFailed = false;
    await _deleteRecorded();
    seconds = 0;
    playing = false;
    playTime = 0;
    await _audio.stop();
    if (online) {
      try {
        if (sessionId.isNotEmpty) await SessionApi.discard(sessionId);
      } on ApiException {
        // 이미 폐기됐어도 새로 시작할 수 있다
      }
      if (!await createRecordingSession() || !await setRecordingDuration()) {
        notifyListeners();
        return;
      }
    }
    go('recording');
  }

  /// 녹음 확인 화면의 재생. 서버 모드에서는 방금 녹음한 파일을 실제로 재생한다.
  Future<void> togglePlay() async {
    if (online && recordedPath != null && _micOnFileExists) {
      if (playing) {
        await _audio.pause();
        playing = false;
      } else {
        await _audio.play(DeviceFileSource(recordedPath!));
        _audio.onPositionChanged.listen((p) {
          playTime = p.inSeconds;
          notifyListeners();
        });
        _audio.onPlayerComplete.listen((_) {
          playing = false;
          playTime = 0;
          notifyListeners();
        });
        playing = true;
      }
      notifyListeners();
      return;
    }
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

  bool get _micOnFileExists => recordedPath != null && !kIsWeb;

  /// 목소리 샘플(wav) 재생
  Future<void> playSample(String label) async {
    try {
      final bytes = await SessionApi.speakerSample(sessionId, label);
      await _audio.play(BytesSource(bytes));
    } on ApiException catch (e) {
      showToast(e.message); // 원본이 지워졌으면 404, AI 서버가 꺼져 있으면 503
    }
  }

  // ---- 분석 → 목소리 연결 → 장면 ----
  List<SpeakerInfo> sSpeakers = [];
  List<SceneCandidate> sScenes = [];
  String aiMessage = ''; // 분석·생성 실패 때 서버가 준 문구
  Timer? _poll;

  List<SceneItem> get sceneItems => online
      ? [
          for (var i = 0; i < sScenes.length; i++)
            SceneItem(
                i,
                sScenes[i].timeRange,
                sScenes[i].title,
                sScenes[i].quote,
                'AI 추정 · ${sScenes[i].rationale}${sScenes[i].features.isEmpty ? '' : '\n관찰된 특징: ${sScenes[i].features.join(', ')}'}'),
        ]
      : scenes;

  void _fail(String msg) {
    _poll?.cancel();
    aiMessage = msg;
    aiError = true;
    notifyListeners();
  }

  /// 분석 시작 → 2.5초마다 상태 확인 → analyzed 면 목소리 연결 화면으로
  Future<void> startAnalysis() async {
    _poll?.cancel();
    aiMessage = '';
    try {
      await SessionApi.analyze(sessionId);
    } on ApiException catch (e) {
      _fail(e.message);
      return;
    }
    _poll = Timer.periodic(const Duration(milliseconds: 2500), (t) async {
      if (screen != 'analysis') {
        t.cancel();
        return;
      }
      try {
        final info = await SessionApi.getSession(sessionId);
        if (info.status == 'analyzed') {
          t.cancel();
          _deleteRecorded();
          sSpeakers = await SessionApi.speakers(sessionId);
          assignments = {for (final sp in sSpeakers) if (sp.userId != null) sp.label: sp.userId!};
          go('speakers');
        } else if (info.status == 'failed') {
          t.cancel();
          _deleteRecorded();
          _fail(info.analysisError ?? 'AI 분석에 실패했어요. 잠시 뒤 다시 시도해 주세요.');
        }
      } on ApiException catch (e) {
        if (e.isNetwork) return; // 잠깐 끊겨도 계속 확인
        t.cancel();
        _fail(e.message);
      }
    });
  }

  /// 목소리 연결 저장 → 장면 후보를 받아 장면 고르기 화면으로
  Future<void> saveSpeakersAndLoadScenes() async {
    try {
      await SessionApi.saveSpeakers(sessionId, Map<String, String>.from(assignments));
      sScenes = await SessionApi.candidates(sessionId);
      selectedScene = null;
      go('scenes');
    } on ApiException catch (e) {
      showToast(e.message);
    }
  }

  // ---- 웹툰 ----
  EpisodeInfo? episode;
  static const styleKeys = ['retro-anime', 'kitsch-doodle', '3d-anime'];

  /// 웹툰 만들기: 새로 요청하거나(실패한 회차면 다시 만들기) 3초마다 상태를 확인한다.
  Future<void> startGeneration() async {
    _poll?.cancel();
    aiMessage = '';
    try {
      final e = episode;
      if (e != null && e.failed) {
        episode = await SessionApi.retryEpisode(e.id);
      } else {
        final i = selectedScene ?? 0;
        episode = await SessionApi.createEpisode(sessionId, sScenes[i].id, styleKeys[selectedStyle]);
      }
    } on ApiException catch (e) {
      if (e.status == 409) {
        showToast(e.message); // 같은 장면을 그리는 중
        go('styles');
      } else {
        _fail(e.message);
      }
      return;
    }
    _poll = Timer.periodic(const Duration(seconds: 3), (t) async {
      if (screen != 'generation') {
        t.cancel();
        return;
      }
      try {
        final ep = await SessionApi.episode(episode!.id);
        episode = ep;
        if (ep.status == 'ready' || ep.status == 'saved') {
          t.cancel();
          _syncPanels(ep);
          go('result');
        } else if (ep.failed) {
          t.cancel();
          _fail(ep.error ?? '웹툰을 완성하지 못했어요. 잠시 뒤 다시 만들어 주세요.');
        }
      } on ApiException catch (e) {
        if (e.isNetwork) return;
        t.cancel();
        _fail(e.message);
      }
    });
  }

  /// 서버 회차의 대사·말하는 사람을 편집 화면 상태에 반영
  void _syncPanels(EpisodeInfo ep) {
    for (final p in ep.panels) {
      if (p.order < 1 || p.order > 4) continue;
      panelTexts[p.order - 1] = p.dialogue;
      panelPeople[p.order - 1] = p.speakerName ?? '';
    }
  }

  /// 컷 하나의 대사·말하는 사람 고치기 (대사 40자 이하). 성공하면 회차를 다시 받아 그림 주소(v)를 갱신한다.
  /// 서버가 그린 컷 그림(토큰 헤더 필요). 없으면 null → 그림체 샘플 이미지를 쓴다.
  String? panelUrl(int i) {
    final ep = episode;
    if (!online || ep == null) return null;
    for (final p in ep.panels) {
      if (p.order == i + 1) return p.imageUrl;
    }
    return null;
  }

  ImageProvider serverImage(String url) => NetworkImage(ApiClient.instance.url(url), headers: ApiClient.instance.authHeaders);

  Future<bool> editPanel(int index, {required String dialogue, String? speakerUserId}) async {
    final ep = episode;
    if (ep == null) return false;
    try {
      await SessionApi.editPanel(ep.id, index + 1, dialogue: dialogue, speakerUserId: speakerUserId);
      episode = await SessionApi.episode(ep.id);
      _syncPanels(episode!);
      notifyListeners();
      return true;
    } on ApiException catch (e) {
      showToast(e.message);
      return false;
    }
  }

  /// 저장하기: 모임 회차 번호가 붙는다
  Future<void> saveComic() async {
    if (online && episode != null) {
      try {
        await SessionApi.saveEpisode(episode!.id);
        episode = await SessionApi.episode(episode!.id);
      } on ApiException catch (e) {
        showToast(e.message);
        return;
      }
    }
    savedNew = true;
    go('saved');
  }

  Future<void> saveProfile() async {
    final p = await SharedPreferences.getInstance();
    await p.setString('episo-profile', displayName);
  }
}
