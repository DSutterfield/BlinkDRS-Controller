"""Authenticated handoff adapter 1.2.0,2026-12-13. Pi final acceptance.

This tests a possible trusted verifier boundary. A MAC authenticates a role,
not recognition correctness. Pi still owns freshness, scoring and acceptance.
Never mint process-local recognition capabilities from an ordinary client row.
"""
import hashlib
import hmac
import json
import secrets

MAX_RESPONSE = 40 * 1024 * 1024
MAX_AGE = 120
DOMAIN = b'BlinkDRS-private-verifier-qualification-v1\0'


class Fallback(ValueError):
    """Retain the original evidence and use Pi's existing native verification."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def issue(binding, now):
    return dict(schema=1, role='private-verifier', nonce=secrets.token_hex(32),
                binding=json.loads(canonical(binding)), issued=now, expires=now + MAX_AGE)


def seal(challenge, rows, capabilities, key):
    body = dict(challenge=challenge, rows=rows, capabilities=capabilities)
    data = canonical(body)
    if len(data) > MAX_RESPONSE:
        raise Fallback('response size')
    mac = hmac.new(key, DOMAIN + data, hashlib.sha256).hexdigest()
    result = canonical(dict(body=body, mac=mac))
    if len(result) > MAX_RESPONSE:
        raise Fallback('response size')
    return result


def open_response(data, challenge, current_binding, key, now):
    if not isinstance(data, bytes) or len(data) > MAX_RESPONSE:
        raise Fallback('response size/type')
    def unique(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise Fallback('duplicate field')
            out[k] = v
        return out
    try:
        value = json.loads(data, object_pairs_hook=unique,
                           parse_constant=lambda _: (_ for _ in ()).throw(Fallback('nonfinite')))
        if set(value) != {'body', 'mac'} or not isinstance(value['mac'], str):
            raise Fallback('envelope shape')
        body = value['body']
        if set(body) != {'challenge', 'rows', 'capabilities'}:
            raise Fallback('body shape')
        if not hmac.compare_digest(value['mac'], hmac.new(key, DOMAIN + canonical(body), hashlib.sha256).hexdigest()):
            raise Fallback('role authentication')
        if canonical(body['challenge']) != canonical(challenge):
            raise Fallback('different challenge')
        if challenge['schema'] != 1 or challenge['role'] != 'private-verifier':
            raise Fallback('role/schema')
        if not challenge['issued'] <= now < challenge['expires'] or challenge['expires'] - challenge['issued'] > MAX_AGE:
            raise Fallback('expired challenge')
        if canonical(challenge['binding']) != canonical(current_binding):
            raise Fallback('stale source/review/gallery/runtime inputs')
        if not isinstance(body['rows'], list) or len(body['rows']) > 256:
            raise Fallback('row bounds')
        return body
    except Fallback:
        raise
    except (ValueError, TypeError, KeyError, RecursionError, OverflowError) as exc:
        raise Fallback('malformed response') from exc


def capture_capabilities(observations, fingerprint):
    """Only called on genuine native outputs, before JSON destroys issuers."""
    from animal_review_routes import group_for, signature
    from cat_path_runtime import Decision, ISSUER
    groups = {}; decisions = {}
    for item in observations:
        keys = group_for(item, observations)
        if item.get('_review_link_keys') and keys is None:
            raise Fallback('native group proof missing')
        keys = tuple(keys or [item['key']])
        members = [next(t for t in observations if t['key'] == k) for k in keys]
        member_hash = digest(sorted(signature(t) for t in members))
        if len(keys) > 1:
            from animal_review_routes import bound
            if not all(bound(t, fingerprint) for t in members):
                raise Fallback('native group source mismatch')
            groups[keys] = dict(keys=list(keys), members_sha256=member_hash, fingerprint=fingerprint)
        d = item.get('_cat_path_decision')
        if d is not None:
            if not isinstance(d, Decision) or d.issuer is not ISSUER or d.fingerprint != fingerprint or digest(d.members) != member_hash:
                raise Fallback('native decision proof invalid')
            claim = dict(keys=list(keys), members_sha256=member_hash, fingerprint=fingerprint,
                         revision=d.revision, identity_id=d.identity_id)
            if keys in decisions and decisions[keys] != claim:
                raise Fallback('inconsistent native decisions')
            decisions[keys] = claim
    return dict(schema=1, groups=list(groups.values()), decisions=list(decisions.values()))


def restore(body, packet, conn, fingerprint):
    """Post-authentication adapter; only protected receipts may reach this seam.

Identity_revision and active profile checks happen here and again in native
qualified()/Pi's unchanged final transaction. Partial restoration is discarded.
"""
    from pc_helper_wire import decode, encode_rows
    from animal_review_routes import signature, group_for
    from cat_presence_policy import certify
    from cat_path_runtime import Decision, ISSUER, qualified
    from pc_helper_revisions import identity_revision
    try:
        _, rows = decode(canonical(dict(packet, observations=body['rows'])))
        if canonical(encode_rows(rows, True)) != canonical(body['rows']):
            raise Fallback('unrecognized row fields')
        caps = body['capabilities']
        if set(caps) != {'schema', 'groups', 'decisions'} or type(caps['schema']) is not int or caps['schema'] != 1:
            raise Fallback('capability schema')
        if not isinstance(caps['groups'], list) or not isinstance(caps['decisions'], list) or len(caps['groups']) > 128 or len(caps['decisions']) > 256:
            raise Fallback('capability bounds')
        by = {t['key']: t for t in rows}; required = {tuple(t['_review_link_keys']) for t in rows if t.get('_review_link_keys')}
        seen = set()
        def members(claim, fields):
            if set(claim) != fields or claim['fingerprint'] != fingerprint:
                raise Fallback('capability source/shape')
            keys = claim['keys']
            if not isinstance(keys, list) or not keys or keys != sorted(set(keys)) or any(k not in by for k in keys):
                raise Fallback('capability membership')
            group = [by[k] for k in keys]
            if digest(sorted(signature(t) for t in group)) != claim['members_sha256']:
                raise Fallback('changed capability pixels/vector/geometry')
            return tuple(keys), group
        common = {'keys', 'members_sha256', 'fingerprint'}
        for claim in caps['groups']:
            keys, group = members(claim, common)
            if keys not in required or keys in seen:
                raise Fallback('unexpected/duplicate group')
            certify(group, fingerprint); seen.add(keys)
        if seen != required:
            raise Fallback('incomplete group proofs')
        seen = set()
        for claim in caps['decisions']:
            keys, group = members(claim, common | {'revision', 'identity_id'})
            if keys in seen or type(claim['revision']) is not int or type(claim['identity_id']) is not int or claim['identity_id'] <= 0:
                raise Fallback('decision bounds/duplicate')
            if claim['revision'] != identity_revision(conn) or any(tuple(group_for(t, rows) or [t['key']]) != keys for t in group):
                raise Fallback('stale decision/group')
            decision = Decision(ISSUER, tuple(sorted(signature(t) for t in group)), fingerprint, claim['revision'], claim['identity_id'])
            for t in group:
                t['_cat_path_decision'] = decision
                if qualified(conn, t, rows, fingerprint) != claim['identity_id']:
                    raise Fallback('inactive/type-changed identity')
            seen.add(keys)
        return rows
    except Fallback:
        raise
    except (ValueError, TypeError, KeyError) as exc:
        raise Fallback('invalid capability payload') from exc


def choose(response, challenge, binding, key, now, packet, conn, fingerprint, native):
    """In-memory fault-injection seam; native callback retains original packet."""
    try:
        body = open_response(response, challenge, binding, key, now)
        return restore(body, packet, conn, fingerprint), 'private-authenticated'
    except Fallback:
        return native(), 'native-fallback'
