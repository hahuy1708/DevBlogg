from rest_framework import serializers

from .models import Post, PostStatus
from .publishing import review_expired


class VersionSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1, required=False)


class RejectSerializer(VersionSerializer):
    reason = serializers.CharField(max_length=1000)


class PostInputSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    summary = serializers.CharField(max_length=500, required=False, allow_blank=True)
    content = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False, default='')
    tags = serializers.ListField(
        child=serializers.RegexField(r'^[\w.+#-]+$', max_length=32),
        max_length=8, required=False,
    )

    def validate_tags(self, tags):
        names = sorted({tag.lower() for tag in tags})
        if any(len(name) > 32 for name in names):
            raise serializers.ValidationError('Use at most 32 characters per tag.')
        return names


class PostPatchSerializer(PostInputSerializer, VersionSerializer):
    def validate(self, attrs):
        if not set(attrs).intersection(('title', 'summary', 'content', 'tags')):
            raise serializers.ValidationError('Provide at least one editable field.')
        return attrs


class ArticleSerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()
    tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field='name')

    class Meta:
        model = Post
        fields = ('id', 'author', 'title', 'summary', 'tags', 'slug', 'published_at', 'updated_at')

    def get_author(self, post) -> str:
        author = post.author
        return author.display_name or author.get_full_name() or author.username


class ArticleDetailSerializer(ArticleSerializer):
    class Meta(ArticleSerializer.Meta):
        fields = ArticleSerializer.Meta.fields + ('content',)


class WorkspaceSerializer(ArticleDetailSerializer):
    status = serializers.SerializerMethodField()
    reviewer = serializers.CharField(source='assigned_moderator.username', read_only=True, default=None)
    review_expired = serializers.SerializerMethodField()

    class Meta(ArticleSerializer.Meta):
        fields = ArticleDetailSerializer.Meta.fields + (
            'version', 'status', 'author_id', 'rejection_reason', 'submitted_at',
            'assigned_moderator_id', 'reviewer', 'claimed_at', 'review_expired',
        )
        read_only_fields = fields

    def get_status(self, post) -> str:
        return PostStatus(post.status).name

    def get_review_expired(self, post) -> bool:
        return review_expired(post)
