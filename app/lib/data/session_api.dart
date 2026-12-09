import 'dart:typed_data';

import 'api_client.dart';

/// 녹음 세션 한 건 (참여자별 동의 상태 포함)
class SessionInfo {
  final String id, groupId, status;
  final int? durationLimitSec;
  final List<({String userId, String name, String consent})> participants;
  final bool allAgreed;
  final String? analysisError;
  const SessionInfo(this.id, this.groupId, this.status, this.durationLimitSec, this.participants, this.allAgreed, this.analysisError);

  bool get ready => status == 'ready';

  factory SessionInfo.fromJson(Map<String, dynamic> j) => SessionInfo(
        j['id'] as String,
        (j['group_id'] ?? '') as String,
        (j['status'] ?? '') as String,
        j['duration_limit_sec'] as int?,
        [
          for (final p in (j['participants'] as List? ?? const []))
            (userId: (p as Map)['user_id'] as String, name: (p['display_name'] ?? '') as String, consent: (p['consent_status'] ?? '') as String),
        ],
        j['all_agreed'] == true,
        j['analysis_error'] as String?,
      );
}

/// AI 가 나눈 화자 (A~D)
class SpeakerInfo {
  final String label, sampleText;
  final String? userId;
  const SpeakerInfo(this.label, this.sampleText, this.userId);
}

/// 장면 후보. `rationale` 은 AI 의 **추정**이고, `features` 는 관찰된 특징(웃음·박수 등)이다.
class SceneCandidate {
  final String id, title, quote, rationale;
  final int rank, startMs, endMs;
  final List<String> features;
  const SceneCandidate(this.id, this.rank, this.startMs, this.endMs, this.title, this.quote, this.rationale, this.features);

  String get timeRange => '${_mmss(startMs)}–${_mmss(endMs)}';
  static String _mmss(int ms) => '${(ms ~/ 60000).toString().padLeft(2, '0')}:${((ms ~/ 1000) % 60).toString().padLeft(2, '0')}';
}

class EpisodePanel {
  final int order;
  final String? speakerUserId, speakerName, imageUrl;
  final String dialogue;
  final bool edited;
  const EpisodePanel(this.order, this.speakerUserId, this.speakerName, this.dialogue, this.imageUrl, this.edited);
}

/// 웹툰 회차 (생성 중 → ready → saved, 실패 시 failed)
class EpisodeInfo {
  final String id, status, title, styleKey;
  final int? episodeNo;
  final String? imageUrl, error;
  final bool sampleImage;
  final List<EpisodePanel> panels;
  const EpisodeInfo(this.id, this.status, this.episodeNo, this.title, this.styleKey, this.imageUrl, this.sampleImage, this.error, this.panels);

  bool get generating => status == 'generating';
  bool get failed => status == 'failed';

  factory EpisodeInfo.fromJson(Map<String, dynamic> j) => EpisodeInfo(
        j['id'] as String,
        (j['status'] ?? '') as String,
        j['episode_no'] as int?,
        (j['title'] ?? '') as String,
        (j['style_key'] ?? '') as String,
        j['image_url'] as String?,
        j['sample_image'] == true,
        j['error'] as String?,
        [
          for (final p in (j['panels'] as List? ?? const []))
            EpisodePanel((p as Map)['order'] as int, p['speaker_user_id'] as String?, p['speaker_name'] as String?,
                (p['dialogue'] ?? '') as String, p['image_url'] as String?, p['edited_by_user'] == true),
        ],
      );
}

/// 저장된 회차 목록의 한 줄
class EpisodeItem {
  final String id, title, styleKey;
  final int no;
  final DateTime? createdAt;
  const EpisodeItem(this.id, this.no, this.title, this.styleKey, this.createdAt);
}

/// 모임별 만화책 (보관함)
class ArchiveBook {
  final String id, name;
  final int memberCount, coverIndex, episodeCount;
  final List<String> headline;
  const ArchiveBook(this.id, this.name, this.memberCount, this.coverIndex, this.episodeCount, this.headline);
}

/// 녹음 세션 · 분석 · 웹툰 · 보관함 (server/docs/app-guide.md §5~8)
class SessionApi {
  SessionApi._();
  static final ApiClient _c = ApiClient.instance;

  // ── 녹음 ─────────────────────────────────────────────────────────
  static Future<SessionInfo> createSession(String groupId, List<String> participantIds) async => SessionInfo.fromJson(
      (await _c.post('/v1/groups/$groupId/sessions', body: {'participant_ids': participantIds, 'creator_consent': false})) as Map<String, dynamic>);

  static Future<SessionInfo> getSession(String id) async => SessionInfo.fromJson((await _c.get('/v1/sessions/$id')) as Map<String, dynamic>);

  static Future<void> setDuration(String id, int seconds) => _c.patch('/v1/sessions/$id', body: {'duration_limit_sec': seconds});

  static Future<void> start(String id) => _c.post('/v1/sessions/$id/start');

  /// 녹음 파일 올리기 (90MB 이하). 파일을 통째로 메모리에 올리지 않고 흘려 보낸다.
  static Future<void> uploadRecording(String id, String filePath, int durationMs) =>
      _c.upload('PUT', '/v1/sessions/$id/recording', filePath: filePath, fields: {'duration_ms': '$durationMs'});

  static Future<void> discard(String id) => _c.post('/v1/sessions/$id/discard');

  // ── 분석 · 목소리 연결 · 장면 ───────────────────────────────────────
  static Future<void> analyze(String id) => _c.post('/v1/sessions/$id/analyze');

  static Future<List<SpeakerInfo>> speakers(String id) async {
    final j = (await _c.get('/v1/sessions/$id/speakers')) as Map<String, dynamic>;
    return [
      for (final e in (j['items'] as List)) SpeakerInfo((e as Map)['label'] as String, (e['sample_text'] ?? '') as String, e['user_id'] as String?),
    ];
  }

  /// 화자 목소리 샘플 (wav, 토큰 헤더 필요). 원본이 지워졌으면 404, AI 서버가 꺼져 있으면 503.
  static Future<Uint8List> speakerSample(String id, String label) => _c.download('/v1/sessions/$id/speakers/$label/sample');

  static Future<void> saveSpeakers(String id, Map<String, String> assignments) =>
      _c.put('/v1/sessions/$id/speakers', body: {'assignments': assignments});

  static Future<List<SceneCandidate>> candidates(String id) async {
    final j = (await _c.get('/v1/sessions/$id/candidates')) as Map<String, dynamic>;
    return [
      for (final e in (j['items'] as List))
        SceneCandidate(
          (e as Map)['id'] as String,
          (e['rank'] ?? 0) as int,
          (e['start_ms'] ?? 0) as int,
          (e['end_ms'] ?? 0) as int,
          (e['title'] ?? '') as String,
          (e['quote'] ?? '') as String,
          (e['rationale'] ?? '') as String,
          [for (final f in (e['observed_features'] as List? ?? const [])) '$f'],
        ),
    ];
  }

  // ── 웹툰 ─────────────────────────────────────────────────────────
  static Future<EpisodeInfo> createEpisode(String sessionId, String candidateId, String styleKey) async => EpisodeInfo.fromJson(
      (await _c.post('/v1/sessions/$sessionId/episodes', body: {'candidate_id': candidateId, 'style_key': styleKey})) as Map<String, dynamic>);

  static Future<EpisodeInfo> episode(String id) async => EpisodeInfo.fromJson((await _c.get('/v1/episodes/$id')) as Map<String, dynamic>);

  static Future<EpisodeInfo> retryEpisode(String id) async => EpisodeInfo.fromJson((await _c.post('/v1/episodes/$id/retry')) as Map<String, dynamic>);

  static Future<void> editPanel(String episodeId, int order, {String? dialogue, String? speakerUserId}) =>
      _c.patch('/v1/episodes/$episodeId/panels/$order', body: {
        if (dialogue != null) 'dialogue': dialogue,
        if (speakerUserId != null) 'speaker_user_id': speakerUserId,
      });

  static Future<void> saveEpisode(String id) => _c.post('/v1/episodes/$id/save');
  static Future<void> deleteEpisode(String id) => _c.delete('/v1/episodes/$id');

  // ── 보관함 ───────────────────────────────────────────────────────
  static Future<List<ArchiveBook>> archive({String? q}) async {
    final j = (await _c.get('/v1/archive', query: {if (q != null && q.trim().isNotEmpty) 'q': q.trim()})) as Map<String, dynamic>;
    return [
      for (final e in (j['items'] as List))
        ArchiveBook(
          (e as Map)['id'] as String,
          (e['name'] ?? '') as String,
          (e['member_count'] ?? 1) as int,
          (e['cover_index'] ?? 0) as int,
          (e['episode_count'] ?? 0) as int,
          [for (final h in (e['headline'] as List? ?? const [])) '$h'],
        ),
    ];
  }

  static Future<List<EpisodeItem>> groupEpisodes(String groupId) async {
    final j = (await _c.get('/v1/groups/$groupId/episodes')) as Map<String, dynamic>;
    return [
      for (final e in (j['items'] as List))
        EpisodeItem((e as Map)['id'] as String, (e['episode_no'] ?? 0) as int, (e['title'] ?? '') as String, (e['style_key'] ?? '') as String,
            DateTime.tryParse((e['created_at'] ?? '') as String)),
    ];
  }
}
