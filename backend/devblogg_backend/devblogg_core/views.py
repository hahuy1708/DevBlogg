from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.response import Response

from devblogg_auth.serializers import BanSerializer
from devblogg_common.permissions import IsAdmin
from .services import ban_user


class BanUserView(generics.GenericAPIView):
    permission_classes = [IsAdmin]
    serializer_class = BanSerializer

    @extend_schema(responses={204: None})
    def post(self, request, user_id):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ban_user(actor=request.user, user_id=user_id, **serializer.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)
