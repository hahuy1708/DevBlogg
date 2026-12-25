from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from django.db import connections
from django.db.models.deletion import ProtectedError
from django.test import TransactionTestCase, skipUnlessDBFeature
from django.utils import timezone
from rest_framework.test import APITestCase

from devblogg_auth.models import User, UserRole
from .models import Comment, ModerationAction, ModerationLog, Post, PostStatus, Tag
from .publishing import Conflict, claim_post


class PublishingTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.writer = User.objects.create_user('writer', 'writer@example.org')
        cls.other = User.objects.create_user('other', 'other@example.org')
        cls.mod = User.objects.create_user('mod', 'mod@example.org', role=UserRole.MODERATOR)
        cls.admin = User.objects.create_user('admin', 'admin@example.org', role=UserRole.ADMIN)

    def request_as(self, user, method, path, data=None, expected=200):
        self.client.force_authenticate(user)
        response = getattr(self.client, method)('/api/' + path, data or {}, format='json')
        self.assertEqual(response.status_code, expected, getattr(response, 'data', None))
        return response.data

    def create(self, actor=None, **changes):
        body = dict(title='Đường đến Django', content='    print("Hi")\n',
                    summary='Intro', tags=['Python', 'C#', 'python'])
        return self.request_as(actor or self.writer, 'post', 'posts/', {**body, **changes}, 201)

    def submit(self, post, actor=None, expected=200):
        return self.request_as(actor or self.writer, 'post', f"posts/{post['id']}/publish/",
                               expected=expected)

    def review(self, post, action, actor=None, expected=200, **payload):
        return self.request_as(actor or self.mod, 'post',
                               f"moderation/posts/{post['id']}/{action}/", payload, expected)

    def test_guest_and_wrong_author_cannot_access_drafts(self):
        draft = self.create(status='PUBLISHED', author_id=str(self.mod.pk))
        self.assertEqual(draft['status'], 'DRAFT')
        self.assertEqual(draft['author'], 'writer')
        self.assertEqual(draft['tags'], ['c#', 'python'])
        self.assertEqual(draft['slug'], 'duong-den-django')
        self.assertTrue(draft['content'].startswith('    '))
        self.assertEqual(self.request_as(None, 'get', 'posts/')['count'], 0)
        self.request_as(None, 'post', 'posts/', expected=401)
        self.request_as(None, 'get', 'posts/me/', expected=401)
        self.request_as(None, 'get', f"posts/{draft['slug']}/", expected=404)
        for actor in [self.other, self.mod]:
            path = f"posts/{draft['id']}/"
            self.request_as(actor, 'get', path, expected=404)
            self.request_as(actor, 'patch', path, {'title': 'Other'}, 404)
            self.request_as(actor, 'delete', path, expected=404)
            self.submit(draft, actor, 404)
            self.assertEqual(self.request_as(actor, 'get', 'posts/me/drafts/')['count'], 0)
        self.assertEqual(self.request_as(self.writer, 'get', 'posts/me/drafts/')['count'], 1)

    def test_retry_after_lost_creation_response(self):
        key = str(uuid4())
        first = self.create(request_id=key)
        retry = {'request_id': key, 'title': 'New paragraph', 'tags': ['django']}
        recovered = self.request_as(self.writer, 'post', 'posts/', retry)
        self.assertEqual(recovered, first)
        self.assertEqual(Post.objects.count(), 1)
        other = self.create(self.other, request_id=key)
        self.assertNotEqual(other['id'], first['id'])
        path = f"posts/{first['id']}/"
        self.request_as(self.writer, 'patch', path, {'version': 1, 'content': 'Updated'})
        self.request_as(self.writer, 'post', 'posts/', retry, 409)
        self.request_as(self.writer, 'delete', path, expected=204)
        self.request_as(self.writer, 'post', 'posts/', retry, 409)
        self.assertEqual(Post.all_objects.count(), 2)

    def test_slug_collisions_and_reserved_names(self):
        original = self.create()
        Post.objects.all().delete()
        other = self.create()
        self.assertNotEqual(original['slug'], other['slug'])
        for name in ['me', str(uuid4()), '你好']:
            article = self.create(self.mod, title=name)
            self.submit(article, self.mod)
            self.request_as(None, 'get', f"posts/{article['slug']}/")

    def test_empty_draft_can_be_saved_but_not_published(self):
        draft = self.create(content=' ')
        self.submit(draft, expected=400)
        self.request_as(self.writer, 'patch', f"posts/{draft['id']}/", {'tags': ['a,b']}, 400)
        self.request_as(self.writer, 'patch', f"posts/{draft['id']}/", {'status': 3}, 400)
        self.assertEqual(Tag.objects.count(), 2)

    def test_normalized_tags_and_long_slugs_round_trip(self):
        first = self.create(title='ﬃ' * 200, tags=['İstanbul'])
        second = self.create(title='ﬃ' * 200)
        self.assertNotEqual(first['slug'], second['slug'])
        for post in (first, second):
            self.assertLessEqual(len(post['slug']), 255)
        self.assertEqual(first['tags'], ['istanbul'])
        updated = self.request_as(self.writer, 'patch', f"posts/{first['id']}/",
                                  {'tags': first['tags'], 'content': 'Changed'})
        self.assertEqual(updated['tags'], first['tags'])

    def test_tag_filter_distinguishes_accents(self):
        for name in ['cafe', 'café']:
            post = self.create(self.mod, title=name, tags=[name])
            self.submit(post, self.mod)
        self.assertEqual(Tag.objects.count(), 2)
        for name in ['cafe', 'café']:
            result = self.request_as(None, 'get', 'posts/', {'tag': name})
            self.assertEqual([post['title'] for post in result['results']], [name])

    def test_publish_claim_and_approve(self):
        post = self.submit(self.create())
        self.assertEqual(post['status'], 'PENDING')
        self.assertEqual(self.request_as(self.writer, 'get', 'posts/me/drafts/')['count'], 0)
        self.request_as(self.writer, 'get', 'moderation/queue/', expected=403)
        self.review(post, 'claim', self.writer, 403)
        self.review(post, 'approve', expected=409)
        claimed = self.review(post, 'claim', version=post['version'])
        self.assertEqual(claimed['status'], 'IN_REVIEW')
        queue = self.request_as(self.admin, 'get', 'moderation/queue/')['results']
        self.assertEqual(queue[0]['reviewer'], 'mod')
        self.review(post, 'claim', self.admin, 409)
        self.review(post, 'approve', self.admin, 403)
        self.review(post, 'reject', self.admin, 403, reason='Other')
        self.request_as(self.writer, 'patch', f"posts/{post['id']}/", {'title': 'Changed'}, 409)
        self.review(post, 'approve', version=claimed['version'])
        feed = self.request_as(None, 'get', 'posts/?tag=PYTHON')
        self.assertEqual(feed['count'], 1)
        self.assertNotIn('content', feed['results'][0])
        self.assertEqual(self.request_as(None, 'get', 'posts/?tag=react')['count'], 0)
        article = self.request_as(None, 'get', f"posts/{post['slug']}/")
        self.assertEqual(article['content'], post['content'])
        self.assertTrue(article['published_at'])
        for key in ['rejection_reason', 'assigned_moderator_id', 'reviewer', 'author_id']:
            self.assertNotIn(key, article)
        self.assertEqual(self.request_as(self.mod, 'get', 'moderation/queue/')['count'], 0)
        self.assertEqual(ModerationLog.objects.count(), 2)

    def test_reject_reason_edit_and_resubmit(self):
        claimed = self.review(self.submit(self.create()), 'claim')
        self.review(claimed, 'reject', expected=400, reason='   ')
        rejected = self.review(claimed, 'reject', reason='Add references')
        self.assertEqual(rejected['status'], 'REJECTED')
        own = self.request_as(self.writer, 'get', 'posts/me/')['results'][0]
        self.assertEqual(own['rejection_reason'], 'Add references')
        self.request_as(None, 'get', f"posts/{own['slug']}/", expected=404)
        updated = self.request_as(self.writer, 'patch', f"posts/{own['id']}/",
                                  {'content': 'References', 'tags': [], 'version': own['version']})
        self.assertEqual(updated['status'], 'PENDING')
        self.assertFalse(updated['rejection_reason'])
        self.assertEqual(updated['tags'], [])
        log = ModerationLog.objects.get(action=ModerationAction.REJECT_POST)
        self.assertEqual(log.reason, 'Add references')

    def test_claim_release_expiry_and_stale_requests(self):
        post = self.submit(self.create())
        old = self.review(post, 'claim')
        self.review(old, 'release', self.admin, 403)
        self.review(old, 'release')
        self.review(old, 'claim')
        self.review(old, 'approve', expected=409, version=old['version'])
        Post.objects.update(claimed_at=timezone.now() - timedelta(minutes=31))
        self.review(old, 'approve', expected=409)
        self.review(old, 'claim', self.admin)
        self.review(old, 'approve', expected=403)
        self.review(old, 'approve', self.admin)

    def test_privileged_publish_and_no_self_review(self):
        for actor in [self.mod, self.admin]:
            article = self.submit(self.create(actor), actor)
            self.assertEqual(article['status'], 'PUBLISHED')
            path = f"posts/{article['id']}/"
            self.request_as(self.other, 'patch', path, {'title': 'No'}, 404)
            updated = self.request_as(actor, 'patch', path, {'title': 'New', 'tags': ['API']})
            self.assertEqual(updated['published_at'], article['published_at'])
            self.assertEqual(updated['slug'], article['slug'])
            self.assertEqual(updated['status'], 'PUBLISHED')
            Post.objects.filter(pk=article['id']).update(status=PostStatus.PENDING)
            self.review(article, 'claim', actor, 403)
            self.submit(article, actor, 409)

    def test_stale_editor_and_soft_delete(self):
        draft = self.create()
        path = f"posts/{draft['id']}/"
        self.request_as(self.writer, 'patch', path, {'title': 'First', 'version': 1})
        self.request_as(self.writer, 'patch', path, {'title': 'Stale', 'version': 1}, 409)
        self.request_as(self.writer, 'delete', path + '?version=1', expected=409)
        self.request_as(self.writer, 'delete', path, expected=204)
        self.assertFalse(Post.objects.exists())
        self.assertIsNotNone(Post.all_objects.get().deleted_at)
        self.submit(draft, expected=404)
        with self.assertRaises(ProtectedError):
            self.writer.delete()

    def test_moderator_can_remove_published_articles(self):
        post = self.submit(self.create(self.admin), self.admin)
        path = f"posts/{post['id']}/"
        self.request_as(self.other, 'delete', path, expected=404)
        before = self.request_as(None, 'get', f"posts/{post['slug']}/")
        self.request_as(self.admin, 'patch', path, {'content': 'Corrected article'})
        self.request_as(self.mod, 'delete', path + f"?version={before['version']}", expected=409)
        self.request_as(self.mod, 'delete', path, expected=204)
        self.request_as(None, 'get', f"posts/{post['slug']}/", expected=404)
        self.assertEqual(self.request_as(None, 'get', 'posts/')['count'], 0)
        self.assertEqual(ModerationLog.objects.get().action, ModerationAction.DELETE_POST)

    def test_soft_deletion_preserves_replies(self):
        self.create()
        parent = Comment.objects.create(author=self.writer, post=Post.objects.get(), content='Hi')
        reply = Comment.objects.create(author=self.other, post=parent.post, parent=parent, content='Hi')
        parent.delete()
        self.assertTrue(parent.is_deleted)
        self.assertEqual(Comment.objects.get(), reply)
        self.assertEqual(Comment.all_objects.count(), 2)


@skipUnlessDBFeature('has_select_for_update')
class ConcurrentReviewTests(TransactionTestCase):
    def test_only_one_moderator_can_claim(self):
        author = User.objects.create_user('writer', 'writer@example.org')
        reviewers = [User.objects.create_user(name, f'{name}@example.org', role=UserRole.MODERATOR)
                     for name in ('anna', 'sam')]
        post = Post.objects.create(author=author, title='Claim', slug='claim', content='Text',
                                   status=PostStatus.PENDING)
        ready = Barrier(2)

        def try_claim(actor):
            try:
                ready.wait(timeout=10)
                return claim_post(actor, post.pk).assigned_moderator_id
            except Conflict:
                return None
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(try_claim, reviewers))
        post.refresh_from_db()
        self.assertEqual(results.count(None), 1)
        self.assertIn(post.assigned_moderator_id, results)
        self.assertEqual(ModerationLog.objects.get().actor_id, post.assigned_moderator_id)
