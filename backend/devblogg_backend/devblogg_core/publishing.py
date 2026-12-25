from datetime import timedelta
from secrets import token_hex
from unicodedata import normalize
from uuid import UUID, uuid5

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError

from devblogg_auth.models import User, UserRole
from .models import ModerationAction, ModerationLog, Post, PostStatus, Tag


REVIEW_WINDOW = timedelta(minutes=30)
REVIEWERS = (UserRole.MODERATOR, UserRole.ADMIN)


class Conflict(APIException):
    status_code = 409
    default_detail = 'This post has changed. Reload it before continuing.'
    default_code = 'post_conflict'


def normalize_tag(tag):
    # Lowercasing capital dotted I adds a combining mark, which is not a word character.
    return normalize('NFC', tag.lower().replace('i\u0307', 'i'))


def published_posts(tag=''):
    posts = Post.objects.filter(status=PostStatus.PUBLISHED)
    if tag:
        posts = posts.filter(tags__name=normalize_tag(tag))
    return posts.select_related('author').prefetch_related('tags').order_by('-published_at', '-id')


def author_posts(author):
    return Post.objects.filter(author=author).select_related(
        'author', 'assigned_moderator'
    ).prefetch_related('tags').order_by('-updated_at', '-id')


def review_queue():
    return Post.objects.filter(status__in=(PostStatus.PENDING, PostStatus.IN_REVIEW)).select_related(
        'author', 'assigned_moderator'
    ).prefetch_related('tags').order_by('submitted_at', 'id')


def review_expired(post):
    return post.status == PostStatus.IN_REVIEW and (
        not post.claimed_at or post.claimed_at <= timezone.now() - REVIEW_WINDOW
        or not post.assigned_moderator_id
    )


def _lock(actor, post_id, version=None):
    try:
        actor = User.objects.select_for_update().get(pk=actor.pk, is_active=True, is_banned=False)
    except User.DoesNotExist as exc:
        raise PermissionDenied() from exc
    try:
        post = Post.objects.select_for_update().get(pk=post_id)
    except Post.DoesNotExist as exc:
        raise NotFound() from exc
    if post.author_id != actor.pk and (actor.effective_role not in REVIEWERS or post.status == PostStatus.DRAFT):
        raise NotFound()
    if version is not None and version != post.version:
        raise Conflict()
    return actor, post


def _save(post):
    post.version += 1
    post.save()
    return post


def _log(post, actor, action, reason=''):
    ModerationLog.objects.create(
        action=action, actor=actor, target_post=post, reason=reason,
        meta_data={'version': post.version, 'author_id': str(post.author_id)},
    )


def _tags(post, names):
    post.tags.set([Tag.objects.get_or_create(name=name)[0] for name in sorted(set(names))])


def _slug(title):
    # Compatibility characters can transliterate to several ASCII letters.
    base = slugify(title.lower().replace('đ', 'd'))[:240].rstrip('-_') or 'post'
    if base == 'me':
        return 'post-me'
    # UUID routes address the author's private copy, never a public slug.
    try:
        UUID(base)
    except ValueError:
        return base
    return f'post-{base}'


@transaction.atomic
def create_post(author, data):
    data = data.copy()
    names = data.pop('tags', [])
    # Scope retries to the writer. The primary key also covers concurrent
    # inserts and remains reserved after a soft delete.
    request_id = data.pop('request_id', None)
    if request_id:
        data['id'] = uuid5(author.pk, str(request_id))
    base = _slug(data['title'])
    slug = base
    for _ in range(5):
        try:
            with transaction.atomic():
                post = Post.objects.create(author=author, slug=slug, **data)
            break
        except IntegrityError:
            if request_id:
                existing = Post.all_objects.filter(pk=data['id'], author=author).first()
                if existing:
                    if existing.is_deleted or existing.version != 1 or existing.status != PostStatus.DRAFT:
                        raise Conflict()
                    return existing, False
            if not Post.all_objects.filter(slug=slug).exists():
                raise
            slug = f'{base}-{token_hex(4)}'
    else:
        raise Conflict('Could not allocate a unique URL. Please retry.')
    _tags(post, names)
    return post, True


def _require_content(post):
    if not post.title.strip() or not post.content.strip():
        raise ValidationError('Add a title and article text before publishing.')


def _submit(post):
    _require_content(post)
    post.status = PostStatus.PENDING
    post.submitted_at = timezone.now()
    post.rejection_reason = ''


def _publish(post):
    _require_content(post)
    post.status = PostStatus.PUBLISHED
    post.published_at = post.published_at or timezone.now()
    post.rejection_reason = ''


@transaction.atomic
def edit_post(actor, post_id, changes, version=None):
    actor, post = _lock(actor, post_id, version)
    if actor.pk != post.author_id:
        raise PermissionDenied()
    if post.status in (PostStatus.PENDING, PostStatus.IN_REVIEW):
        raise Conflict('Editing is locked while this post is in the review queue.')
    for field in ('title', 'content', 'summary'):
        if field in changes:
            setattr(post, field, changes[field])
    if 'tags' in changes:
        _tags(post, changes['tags'])
    if post.status == PostStatus.REJECTED:
        _submit(post)
    elif post.status == PostStatus.PUBLISHED:
        _require_content(post)
    return _save(post)


@transaction.atomic
def submit_post(actor, post_id, version=None):
    actor, post = _lock(actor, post_id, version)
    if actor.pk != post.author_id:
        raise PermissionDenied()
    if post.status != PostStatus.DRAFT:
        raise Conflict('Only drafts can be submitted.')
    if actor.effective_role in REVIEWERS:
        _publish(post)
    else:
        _submit(post)
    return _save(post)


@transaction.atomic
def delete_post(actor, post_id, version=None):
    actor, post = _lock(actor, post_id, version)
    if post.author_id != actor.pk:
        _log(post, actor, ModerationAction.DELETE_POST)
    post.delete()


@transaction.atomic
def claim_post(actor, post_id, version=None):
    actor, post = _lock(actor, post_id, version)
    if actor.effective_role not in REVIEWERS or post.author_id == actor.pk:
        raise PermissionDenied('You cannot review this article.')
    if post.status != PostStatus.PENDING and not review_expired(post):
        raise Conflict('This post is no longer available to claim.')
    post.status = PostStatus.IN_REVIEW
    post.assigned_moderator = actor
    post.claimed_at = timezone.now()
    _save(post)
    _log(post, actor, ModerationAction.CLAIM_POST)
    return post


@transaction.atomic
def finish_review(actor, post_id, action, reason='', version=None):
    actor, post = _lock(actor, post_id, version)
    if actor.effective_role not in REVIEWERS or post.author_id == actor.pk:
        raise PermissionDenied()
    if post.status != PostStatus.IN_REVIEW or review_expired(post):
        raise Conflict('Claim this post again before deciding.')
    if actor.pk != post.assigned_moderator_id:
        raise PermissionDenied('Only the assigned reviewer may decide.')
    if action == ModerationAction.REJECT_POST:
        if not reason.strip():
            raise ValidationError({'reason': 'Explain why this post needs changes.'})
        post.status = PostStatus.REJECTED
        post.rejection_reason = reason.strip()
    elif action == ModerationAction.APPROVE_POST:
        _publish(post)
    elif action == ModerationAction.RELEASE_POST:
        post.status = PostStatus.PENDING
    else:
        raise ValidationError('Unknown review action.')
    post.assigned_moderator = None
    post.claimed_at = None
    _save(post)
    _log(post, actor, action, reason=reason)
    return post
