from __future__ import annotations

from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from rbac.permissions import IsAdminRole

from .frappe_client import (
    create_frappe_issue,
    create_frappe_todo,
    get_frappe_issues,
    get_frappe_todos,
    get_frappe_user_profile,
    send_frappe_email,
    update_frappe_user_profile,
    upload_frappe_file,
)

MAX_FRAPPE_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


class EmailValidationSerializer(serializers.Serializer):
    """Validate outgoing Frappe email notification payloads."""

    to = serializers.EmailField()
    subject = serializers.CharField(max_length=200)
    message = serializers.CharField()


class IssueCreateSerializer(serializers.Serializer):
    """Validate Frappe Issue creation payloads."""

    subject = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    priority = serializers.ChoiceField(
        choices=["Low", "Medium", "High"],
        required=False,
        default="Medium",
    )


class TodoCreateSerializer(serializers.Serializer):
    """Validate Frappe ToDo creation payloads."""

    description = serializers.CharField()
    priority = serializers.ChoiceField(
        choices=["Low", "Medium", "High"],
        required=False,
        default="Medium",
    )
    date = serializers.DateField(required=False, allow_null=True, default=None)


class FrappeProfileSyncSerializer(serializers.Serializer):
    """Validate Frappe User profile sync payloads."""

    first_name = serializers.CharField(max_length=140, required=False, allow_blank=True)
    middle_name = serializers.CharField(max_length=140, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=140, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    username = serializers.CharField(max_length=140, required=False, allow_blank=True)
    gender = serializers.CharField(max_length=30, required=False, allow_blank=True)
    birth_date = serializers.DateField(required=False, allow_null=True, default=None)


class FrappeIssuesView(APIView):
    """Return active Frappe issues for authenticated users."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        issue_status = request.query_params.get("status", "Open")
        issues = get_frappe_issues(status=issue_status)
        return Response({"issues": issues})


class FrappeCreateIssueView(APIView):
    """Create a new Frappe Issue for authenticated users."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = IssueCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        issue, error_detail = create_frappe_issue(
            subject=serializer.validated_data["subject"],
            description=serializer.validated_data["description"],
            priority=serializer.validated_data["priority"],
            raised_by=getattr(request.user, "email", None),
        )
        if issue:
            return Response({"issue": issue}, status=status.HTTP_201_CREATED)
        return Response(
            {"error": error_detail or "Failed to create issue in Frappe"},
            status=status.HTTP_502_BAD_GATEWAY,
        )


class FrappeTodosView(APIView):
    """Return Frappe ToDo tasks for authenticated users."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        todo_status = request.query_params.get("status", "Open")
        todos = get_frappe_todos(status=todo_status)
        return Response({"todos": todos})


class FrappeCreateTodoView(APIView):
    """Create a new Frappe ToDo task for authenticated users."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TodoCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        due_date = serializer.validated_data.get("date")
        todo, error_detail = create_frappe_todo(
            description=serializer.validated_data["description"],
            priority=serializer.validated_data["priority"],
            due_date=due_date.isoformat() if due_date else None,
        )
        if todo:
            return Response({"todo": todo}, status=status.HTTP_201_CREATED)
        return Response(
            {"error": error_detail or "Failed to create ToDo in Frappe"},
            status=status.HTTP_502_BAD_GATEWAY,
        )


class FrappeEmailView(APIView):
    """Trigger an outgoing email through Frappe (Admin / Superadmin only)."""

    permission_classes = [IsAdminRole]

    def post(self, request):
        serializer = EmailValidationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        success, error_detail = send_frappe_email(
            to_email=serializer.validated_data["to"],
            subject=serializer.validated_data["subject"],
            message=serializer.validated_data["message"],
        )
        if success:
            return Response({"status": "ok", "message": "Email queued successfully"})
        return Response(
            {"error": error_detail or "Failed to send email via Frappe"},
            status=status.HTTP_502_BAD_GATEWAY,
        )


class FrappeFileUploadView(APIView):
    """Upload a file to Frappe's File DocType (Admin / Superadmin only)."""

    permission_classes = [IsAdminRole]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return Response(
                {"error": "No file provided"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if uploaded_file.size > MAX_FRAPPE_FILE_SIZE:
            return Response(
                {"error": f"File size exceeds {MAX_FRAPPE_FILE_SIZE} bytes"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        result = upload_frappe_file(uploaded_file)
        if result:
            return Response(
                {
                    "file_url": result.get("file_url"),
                    "file_name": result.get("file_name"),
                }
            )
        return Response(
            {"error": "Failed to upload file to Frappe"},
            status=status.HTTP_502_BAD_GATEWAY,
        )


class FrappeUserProfileView(APIView):
    """Two-way sync between the authenticated user's profile and their Frappe User record."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_email = getattr(request.user, "email", "")
        data, error_detail = get_frappe_user_profile(user_email)
        if data is None:
            return Response(
                {"error": error_detail or "Failed to fetch profile from Frappe"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        first_name = (data.get("first_name") or "").strip()
        middle_name = (data.get("middle_name") or "").strip()
        last_name = (data.get("last_name") or "").strip()
        name_parts = [part for part in [first_name, middle_name, last_name] if part]
        frappe_full_name = " ".join(name_parts) or (data.get("full_name") or "").strip()
        frappe_phone = (data.get("phone") or data.get("mobile_no") or "").strip()[:30]
        frappe_username = (data.get("username") or "").strip()[:140]
        frappe_gender = (data.get("gender") or "").strip()[:30]
        raw_birth_date = (data.get("birth_date") or "").strip()

        update_fields: list[str] = []
        if frappe_full_name and frappe_full_name[:255] != request.user.full_name:
            request.user.full_name = frappe_full_name[:255]
            update_fields.append("full_name")
        if frappe_phone != request.user.phone:
            request.user.phone = frappe_phone
            update_fields.append("phone")
        if frappe_username != request.user.username:
            request.user.username = frappe_username
            update_fields.append("username")
        if frappe_gender != request.user.gender:
            request.user.gender = frappe_gender
            update_fields.append("gender")

        current_bd = request.user.birth_date.isoformat() if request.user.birth_date else ""
        if raw_birth_date != current_bd:
            if raw_birth_date:
                from datetime import date as dt_date

                try:
                    request.user.birth_date = dt_date.fromisoformat(raw_birth_date)
                    update_fields.append("birth_date")
                except ValueError:
                    pass
            else:
                request.user.birth_date = None
                update_fields.append("birth_date")

        if update_fields:
            request.user.save(update_fields=[*update_fields, "updated_at"])

        return Response(
            {
                "status": "ok",
                "updated": bool(update_fields),
                "full_name": request.user.full_name,
                "username": request.user.username,
                "phone": request.user.phone,
                "gender": request.user.gender,
                "birth_date": (
                    request.user.birth_date.isoformat() if request.user.birth_date else None
                ),
            }
        )

    def patch(self, request):
        serializer = FrappeProfileSyncSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_email = getattr(request.user, "email", "")
        birth_date_val = serializer.validated_data.get("birth_date")
        data, error_detail = update_frappe_user_profile(
            email=user_email,
            first_name=serializer.validated_data.get("first_name"),
            middle_name=serializer.validated_data.get("middle_name"),
            last_name=serializer.validated_data.get("last_name"),
            phone=serializer.validated_data.get("phone"),
            username=serializer.validated_data.get("username"),
            gender=serializer.validated_data.get("gender"),
            birth_date=birth_date_val.isoformat() if birth_date_val else "",
        )
        if data is not None:
            return Response({"status": "ok", "frappe_user": data})
        return Response(
            {"error": error_detail or "Failed to sync profile to Frappe"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
