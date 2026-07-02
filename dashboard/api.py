from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import CanViewDashboardStats
from .serializers import DashboardStatsQuerySerializer
from .services import DashboardStatsService


class DashboardStatsView(APIView):
    """Return clinic operational KPIs for a single day."""

    permission_classes = [IsAuthenticated, CanViewDashboardStats]

    def get(self, request):
        query = DashboardStatsQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        stats = DashboardStatsService.get_today_stats(
            date=query.validated_data.get('date'),
        )
        return Response(stats)
