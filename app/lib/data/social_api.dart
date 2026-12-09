import 'package:flutter/material.dart';

import '../data.dart';
import 'api_client.dart';

/// 친구 요청 한 건 (받은 요청 목록용)
class FriendRequest {
  final String id;
  final Friend user;
  const FriendRequest(this.id, this.user);
}

/// 핸들 검색 결과. `relation`: none | friend | request_sent | request_received
class UserSearchResult {
  final Friend user;
  final String relation;
  const UserSearchResult(this.user, this.relation);
}

/// 모임 상세에서 필요한 부분
class GroupDetail {
  final String id, name;
  final List<String> headline;
  final int coverIndex;
  final List<({String userId, String name, String status})> members;
  const GroupDetail(this.id, this.name, this.headline, this.coverIndex, this.members);
}

/// QR 초대 코드 (10분 유효)
class InviteCode {
  final String code, joinUrl;
  final DateTime expiresAt;
  const InviteCode(this.code, this.joinUrl, this.expiresAt);
}

/// QR 미리 보기
class InvitePreview {
  final String groupId, groupName;
  final int memberCount;
  final bool alreadyMember;
  const InvitePreview(this.groupId, this.groupName, this.memberCount, this.alreadyMember);
}

const _palette = [Color(0xFFFFF9C7), Color(0xFFDDCCFA), Color(0xFFE9FF91), Color(0xFFDCE5FF), Color(0xFFFFE8EF)];
const _groupIcons = ['users', 'spark', 'clock'];
const _groupAccents = [Color(0xFFEEE5FF), Color(0xFFEFFFB2), Color(0xFFFFF2A8)];

/// 친구 배경색과 이니셜은 서버가 주지 않고 앱이 `user_id` 로 정한다.
Color colorForUser(String id) => _palette[id.codeUnits.fold<int>(0, (a, b) => a + b) % _palette.length];

Friend friendFromJson(Map<String, dynamic> j, {String? idKey}) {
  final id = (j[idKey ?? 'user_id'] ?? j['id']) as String;
  final name = ((j['display_name'] ?? '') as String).trim();
  return Friend(id, name.isEmpty ? '이름 없음' : name, (j['handle'] ?? '') as String, colorForUser(id),
      name.isEmpty ? '?' : name.substring(0, 1),
      photoUrl: j['photo_url'] as String?);
}

GroupSummary groupFromJson(Map<String, dynamic> j) {
  final cover = (j['cover_index'] ?? 0) as int;
  return GroupSummary(j['id'] as String, j['name'] as String, (j['member_count'] ?? 1) as int,
      _groupIcons[cover % _groupIcons.length], _groupAccents[cover % _groupAccents.length], j['has_activity'] == true,
      headline: [for (final h in (j['headline'] as List? ?? const [])) '$h'], coverIndex: cover);
}

/// 친구 · 모임 · QR 초대 (server/docs/app-guide.md §4)
class SocialApi {
  SocialApi._();
  static final ApiClient _c = ApiClient.instance;

  static Future<({List<Friend> friends, Map<String, String> nicknames})> friends() async {
    final j = (await _c.get('/v1/friends')) as Map<String, dynamic>;
    final items = [for (final e in (j['items'] as List)) e as Map<String, dynamic>];
    return (
      friends: [for (final e in items) friendFromJson(e)],
      nicknames: {
        for (final e in items)
          if ((e['nickname'] ?? '') != '') e['user_id'] as String: e['nickname'] as String,
      },
    );
  }

  static Future<List<FriendRequest>> incomingRequests() async {
    final j = (await _c.get('/v1/friend-requests', query: {'direction': 'incoming'})) as Map<String, dynamic>;
    return [
      for (final e in (j['items'] as List))
        FriendRequest((e as Map)['id'] as String, friendFromJson(e['user'] as Map<String, dynamic>)),
    ];
  }

  /// 핸들이 정확히 일치할 때만 찾는다. 없으면 `null`.
  static Future<UserSearchResult?> search(String handle) async {
    try {
      final j = (await _c.get('/v1/users/search', query: {'handle': handle})) as Map<String, dynamic>;
      return UserSearchResult(friendFromJson(j), (j['relation'] ?? 'none') as String);
    } on ApiException catch (e) {
      if (e.status == 404 || e.status == 400) return null;
      rethrow;
    }
  }

  static Future<void> sendRequest(String userId) => _c.post('/v1/friend-requests', body: {'user_id': userId});
  static Future<void> acceptRequest(String id) => _c.post('/v1/friend-requests/$id/accept');
  static Future<void> declineRequest(String id) => _c.post('/v1/friend-requests/$id/decline');
  static Future<void> removeFriend(String userId) => _c.delete('/v1/friends/$userId');
  static Future<void> setNickname(String userId, String nickname) =>
      _c.put('/v1/friends/$userId/nickname', body: {'nickname': nickname});

  static Future<List<GroupSummary>> groups() async {
    final j = (await _c.get('/v1/groups')) as Map<String, dynamic>;
    return [for (final e in (j['items'] as List)) groupFromJson(e as Map<String, dynamic>)];
  }

  static GroupDetail _detail(Map<String, dynamic> j) => GroupDetail(
        j['id'] as String,
        j['name'] as String,
        [for (final h in (j['headline'] as List? ?? const [])) '$h'],
        (j['cover_index'] ?? 0) as int,
        [
          for (final m in (j['members'] as List))
            (userId: (m as Map)['user_id'] as String, name: (m['display_name'] ?? '') as String, status: (m['status'] ?? 'joined') as String),
        ],
      );

  static Future<GroupDetail> group(String id) async => _detail((await _c.get('/v1/groups/$id')) as Map<String, dynamic>);

  /// 새 모임. 같은 멤버 구성의 모임이 있으면 `duplicateOf` 에 그 모임 id 가 온다.
  static Future<({GroupDetail group, String? duplicateOf})> createGroup(String name, List<String> inviteeIds) async {
    final j = (await _c.post('/v1/groups', body: {'name': name, 'invitee_ids': inviteeIds})) as Map<String, dynamic>;
    return (group: _detail(j), duplicateOf: j['duplicate_of'] as String?);
  }

  static Future<void> inviteMembers(String groupId, List<String> userIds) =>
      _c.post('/v1/groups/$groupId/invites', body: {'user_ids': userIds});

  static Future<void> leaveGroup(String groupId) => _c.delete('/v1/groups/$groupId/members/me');

  static Future<InviteCode> createInviteCode(String groupId) async {
    final j = (await _c.post('/v1/groups/$groupId/invite-code')) as Map<String, dynamic>;
    return InviteCode(j['code'] as String, j['join_url'] as String, DateTime.parse(j['expires_at'] as String));
  }

  static Future<InvitePreview> previewInvite(String code) async {
    final j = (await _c.get('/v1/invites/$code')) as Map<String, dynamic>;
    final g = j['group'] as Map<String, dynamic>;
    return InvitePreview(g['id'] as String, g['name'] as String, (g['member_count'] ?? 0) as int, j['already_member'] == true);
  }

  static Future<void> joinByInvite(String code) => _c.post('/v1/invites/$code/join');
}
