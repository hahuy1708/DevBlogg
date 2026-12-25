from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from devblogg_common.permissions import IsModeratorOrAdmin
from . import publishing
from .models import ModerationAction, Post, PostStatus
from .serializers import (
    ArticleDetailSerializer, ArticleSerializer, CreatePostSerializer, PostPatchSerializer,
    RejectSerializer, VersionSerializer, WorkspaceSerializer,
)


class PostPages(PageNumberPagination):
    page_size = 12


def validated(serializer):
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


@extend_schema_view(get=extend_schema(parameters=[OpenApiParameter('tag', str)]))
class Feed(generics.ListAPIView):
    permission_classes = [IsAuthenticatedOrReadOnly]
    pagination_class = PostPages
    serializer_class = ArticleSerializer

    def get_queryset(self):
        return publishing.published_posts(self.request.query_params.get('tag', '')).defer('content')

    @extend_schema(request=CreatePostSerializer, responses={200: WorkspaceSerializer, 201: WorkspaceSerializer})
    def post(self, request):
        data = validated(CreatePostSerializer(data=request.data))
        post, created = publishing.create_post(request.user, data)
        return Response(WorkspaceSerializer(post).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class Article(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = ArticleDetailSerializer
    lookup_field = 'slug'
    queryset = publishing.published_posts()


class MyPosts(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = PostPages
    serializer_class = WorkspaceSerializer
    drafts = False

    def get_queryset(self):
        posts = publishing.author_posts(self.request.user)
        return posts.filter(status=PostStatus.DRAFT) if self.drafts else posts


@extend_schema_view(get=extend_schema(operation_id='my_post_retrieve'))
class MyPost(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = WorkspaceSerializer
    queryset = Post.objects.none()

    def get_object(self):
        return get_object_or_404(publishing.author_posts(self.request.user), pk=self.kwargs['pk'])

    @extend_schema(request=PostPatchSerializer, responses=WorkspaceSerializer)
    def patch(self, request, pk):
        changes = validated(PostPatchSerializer(data=request.data, partial=True))
        version = changes.pop('version', None)
        post = publishing.edit_post(request.user, pk, changes, version)
        return Response(WorkspaceSerializer(post).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        data = validated(VersionSerializer(data=request.query_params))
        publishing.delete_post(request.user, pk, **data)
        return Response(status=status.HTTP_204_NO_CONTENT)


class Queue(generics.ListAPIView):
    permission_classes = [IsModeratorOrAdmin]
    pagination_class = PostPages
    serializer_class = WorkspaceSerializer
    queryset = publishing.review_queue()


class PostAction(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = VersionSerializer
    decision = None

    @extend_schema(responses=WorkspaceSerializer)
    def post(self, request, pk):
        data = validated(self.get_serializer(data=request.data))
        if self.decision is None:
            post = publishing.submit_post(request.user, pk, **data)
        elif self.decision == ModerationAction.CLAIM_POST:
            post = publishing.claim_post(request.user, pk, **data)
        else:
            post = publishing.finish_review(request.user, pk, self.decision, **data)
        return Response(WorkspaceSerializer(post).data)


def review_action(action):
    return PostAction.as_view(
        permission_classes=[IsModeratorOrAdmin], decision=action,
        serializer_class=RejectSerializer if action == ModerationAction.REJECT_POST else VersionSerializer,
    )
