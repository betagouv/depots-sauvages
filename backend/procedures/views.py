from datetime import timedelta

from django.http import Http404
from django.utils import timezone
from rest_framework import mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from backend.constatations.concurrency import check_optimistic_lock
from backend.constatations.models import Constatation
from backend.constatations.views import get_user_constatations_queryset
from backend.laposte.client import sync_laposte_tracking
from backend.procedures.constants import FINAL_DECISIONS
from backend.procedures.models import SuiviProcedure
from backend.procedures.serializers import SuiviProcedureSerializer, SuiviProcedureStaffSerializer
from backend.throttling.throttles import LaPosteRefreshThrottle


class SuiviProcedureViewSet(
    mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet
):
    lookup_field = "constatation_id"
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return SuiviProcedure.objects.all()
        return SuiviProcedure.objects.filter(constatation__in=get_user_constatations_queryset(user))

    def get_serializer_class(self):
        if self.request.user and self.request.user.is_staff:
            return SuiviProcedureStaffSerializer
        return SuiviProcedureSerializer

    def get_object(self):
        """
        Retrieves or automatically creates the SuiviProcedure object for the given constatation.
        Access rules:
        - Staff members can access and update the procedure for any Constatation (used by backoffice).
        - Users in a team can access procedures of all Constatations belonging to that team.
        - Users without a team can only access procedures for Constatations they created.
        """
        constatation_id = self.kwargs.get(self.lookup_field)
        if self.request.user.is_staff:
            constatation = Constatation.objects.filter(id=constatation_id).first()
        else:
            constatation = (
                get_user_constatations_queryset(self.request.user)
                .filter(id=constatation_id)
                .first()
            )
        if not constatation:
            raise Http404(f"Constatation with ID {constatation_id} not found or access denied.")
        obj, _ = SuiviProcedure.objects.get_or_create(
            constatation_id=constatation_id,
            defaults={"updated_by": self.request.user},
        )
        self.check_object_permissions(self.request, obj)
        return obj

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        conflict_response = check_optimistic_lock(instance, request.data)
        if conflict_response:
            return conflict_response
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        if getattr(instance, "_prefetched_objects_cache", None):
            instance._prefetched_objects_cache = {}
        return Response(serializer.data)

    def perform_update(self, serializer):
        old_tracking = (serializer.instance.numero_suivi_lettre or "").strip()
        new_tracking = (
            serializer.validated_data.get("numero_suivi_lettre", old_tracking) or ""
        ).strip()
        extra_kwargs = {"updated_by": self.request.user}
        if new_tracking != old_tracking:
            extra_kwargs.update(
                {
                    "laposte_statut_code": "",
                    "laposte_statut_libelle": "",
                    "laposte_statut_date": None,
                    "laposte_est_final": False,
                    "laposte_derniere_synchro": None,
                    "laposte_erreur": "",
                }
            )
            # The recorded information described the previous letter
            instance = serializer.instance
            describes_previous_letter = instance.laposte_statut_code or instance.ar_statut == "npai"
            if describes_previous_letter and instance.decision_poursuite not in FINAL_DECISIONS:
                previous = {
                    "lettre_envoyee_date": None,
                    "ar_statut": "",
                    "ar_presentation_date": None,
                }
                for field, empty_value in previous.items():
                    known_value = getattr(instance, field)
                    # A different value in the same request is the agent's own input
                    if serializer.validated_data.get(field, known_value) == known_value:
                        extra_kwargs[field] = empty_value
        serializer.save(**extra_kwargs)

    @action(
        detail=True,
        methods=["post"],
        url_path="actualiser-suivi-laposte",
        throttle_classes=[LaPosteRefreshThrottle],
    )
    def refresh_laposte_tracking(self, request, *args, **kwargs):
        instance = self.get_object()
        raw_force = request.data.get("force")
        if isinstance(raw_force, str):
            force_from_data = raw_force.lower() == "true"
        else:
            force_from_data = bool(raw_force)
        force = force_from_data or request.query_params.get("force", "").lower() == "true"
        if (
            not force
            and instance.laposte_derniere_synchro is not None
            and timezone.now() - instance.laposte_derniere_synchro < timedelta(seconds=30)
        ):
            return Response(self.get_serializer(instance).data)
        sync_laposte_tracking(instance, force=force)
        return Response(self.get_serializer(instance).data)
