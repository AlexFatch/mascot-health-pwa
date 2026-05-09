"""
MASCOT Health Django Backend
=============================
Complete production-ready backend for the MASCOT Health PWA.
Provides anonymous, privacy-preserving API endpoints for student health resources.

Installation:
  1. pip install django djangorestframework django-cors-headers
  2. Add to INSTALLED_APPS: 'rest_framework', 'corsheaders', 'health'
  3. Add CorsMiddleware to MIDDLEWARE (first position)
  4. Configure CORS_ALLOWED_ORIGINS and other settings (see bottom)
"""

# ============================================================
# 1. MODELS (health/models.py)
# ============================================================

from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
import uuid
import secrets


class Student(AbstractUser):
    """
    Anonymous student profile. No PII required beyond optional PIN.
    The student_code is a UUID, not their real student ID (privacy-preserving).
    
    WHY THIS MODEL?
    - Extends AbstractUser for optional future authentication
    - student_code: unique identifier for tracking sessions without PII
    - pin_hash: optional bcrypt hash for PIN-protected request tracking
    - stealth_mode: remember user's privacy preference
    - created_at: track when anonymous sessions started
    """
    student_code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    campus = models.CharField(
        max_length=100,
        blank=True,
        help_text="Campus location (optional, for filtering clinics)"
    )
    pin_hash = models.CharField(
        max_length=128,
        blank=True,
        help_text="bcrypt hash of 4-digit PIN for request tracking (optional)"
    )
    stealth_mode = models.BooleanField(
        default=False,
        help_text="Remember if student prefers stealth mode branding"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Student'
        indexes = [models.Index(fields=['student_code'])]

    def __str__(self):
        return f"Student {self.student_code}"


class PreventionMethod(models.Model):
    """
    Information library for prevention methods.
    This is the core content that drives decision-making.
    
    WHY?
    - Centralized source of truth for health information
    - Can be updated by admins without code changes
    - Cached by frontend for offline access
    - Searchable and filterable by category
    """
    CATEGORY_CHOICES = [
        ('hiv', 'HIV Prevention'),
        ('pregnancy', 'Pregnancy Prevention'),
        ('sti', 'STI Prevention'),
        ('dual', 'Dual Protection (HIV + Pregnancy)'),
    ]
    
    name = models.CharField(max_length=200, unique=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, db_index=True)
    emoji = models.CharField(max_length=10, default='🛡️')
    
    # Medical details
    effectiveness = models.CharField(
        max_length=20,
        blank=True,
        help_text="e.g., '98%', 'Use correctly', '94%'"
    )
    duration = models.CharField(
        max_length=50,
        blank=True,
        help_text="e.g., 'Single use', '3 years', '1 month'"
    )
    cost = models.CharField(max_length=50, default='Free')
    
    # Instructions
    how_to_use = models.TextField(help_text="Step-by-step instructions")
    side_effects = models.TextField(blank=True, help_text="Possible side effects")
    
    # Metadata
    requires_clinic = models.BooleanField(
        default=False,
        help_text="Must visit clinic to access?"
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Whether this method is currently available"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Prevention Methods'
        ordering = ['category', 'name']
        indexes = [models.Index(fields=['category', 'is_active'])]

    def __str__(self):
        return f"{self.emoji} {self.name}"


class CampusClinic(models.Model):
    """
    Campus health service locations with real-time status.
    
    WHY?
    - Students know WHERE to go for commodities
    - Status shows if clinic is busy (queue management)
    - Maps integration for directions
    - Services field shows what each clinic stocks
    """
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('busy', 'Busy (Long Queue)'),
        ('closed', 'Closed'),
    ]
    
    name = models.CharField(max_length=200)
    address = models.TextField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='closed',
        db_index=True
    )
    hours = models.CharField(
        max_length=200,
        help_text="e.g., 'Mon-Fri 8am-5pm, Sat 9am-1pm'"
    )
    phone = models.CharField(max_length=20, blank=True)
    
    services = models.ManyToManyField(
        'CommodityType',
        blank=True,
        help_text="Commodities available at this clinic"
    )
    
    # Metadata
    campus_name = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        help_text="Which campus this clinic serves"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        indexes = [models.Index(fields=['status', 'campus_name'])]

    def __str__(self):
        return self.name


class CommodityType(models.Model):
    """
    Types of health commodities students can request.
    
    WHY?
    - Flexible; can add new commodities without code changes
    - Tracks availability and clinic requirements
    - Enables filtering in requests
    """
    name = models.CharField(max_length=100, unique=True)
    is_free = models.BooleanField(default=True)
    requires_clinic = models.BooleanField(
        default=False,
        help_text="Must visit clinic in person?"
    )
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = 'Commodity Types'
        ordering = ['name']

    def __str__(self):
        return self.name


class CommodityRequest(models.Model):
    """
    Anonymous commodity requests from students.
    
    WHY THIS DESIGN?
    - reference: human-readable (easier than UUID for verbal communication)
    - session_token: allows tracking WITHOUT authentication (privacy)
    - No student name/ID: completely anonymous
    - Status workflow: students see progress in real-time
    """
    STATUS_CHOICES = [
        ('submitted', 'Submitted'),
        ('processing', 'Being Processed'),
        ('ready', 'Ready for Collection'),
        ('collected', 'Collected'),
        ('cancelled', 'Cancelled'),
    ]
    
    # Reference code (auto-generated)
    reference = models.CharField(
        max_length=20,
        unique=True,
        editable=False,
        db_index=True
    )
    
    # Session tracking (no auth needed)
    student = models.ForeignKey(
        Student,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Optional; if student authenticated"
    )
    session_token = models.UUIDField(
        default=uuid.uuid4,
        db_index=True,
        help_text="For anonymous tracking without authentication"
    )
    
    # Request details
    items = models.ManyToManyField(CommodityType, help_text="What they're requesting")
    clinic = models.ForeignKey(
        CampusClinic,
        on_delete=models.PROTECT,
        help_text="Where they want to pick up"
    )
    collection_preference = models.CharField(
        max_length=20,
        default='morning',
        choices=[('morning', 'Morning (8am-12pm)'), ('afternoon', 'Afternoon (12pm-5pm)')]
    )
    notes = models.TextField(blank=True, help_text="Any special requests/notes")
    
    # Status & timestamps
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='submitted',
        db_index=True
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    ready_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-submitted_at']
        indexes = [
            models.Index(fields=['reference', 'session_token']),
            models.Index(fields=['status', 'submitted_at']),
        ]

    def save(self, *args, **kwargs):
        if not self.reference:
            # Generate human-readable reference: UZ-XXXX
            while True:
                ref = f"UZ-{secrets.randbelow(10000):04d}"
                if not CommodityRequest.objects.filter(reference=ref).exists():
                    self.reference = ref
                    break
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reference} ({self.status})"


class DecisionHubSession(models.Model):
    """
    Anonymous records of decision hub usage.
    Used for health planning analytics (NO PII).
    
    WHY?
    - Health services understand student concerns without names
    - Aggregate data: "80% of users worried about pregnancy"
    - Plan resources accordingly
    - Never identifies individuals
    """
    SITUATION_CHOICES = [
        ('active', 'I\'m sexually active'),
        ('starting', 'Just starting'),
        ('curious', 'Just curious'),
    ]
    
    CONCERN_CHOICES = [
        ('hiv', 'HIV worried'),
        ('pregnancy', 'Pregnancy worried'),
        ('both', 'Both HIV & pregnancy'),
        ('curious', 'Just curious'),
    ]
    
    PRIVACY_CHOICES = [
        ('home', 'Home alone'),
        ('shared', 'Shared house'),
        ('campus', 'Campus'),
        ('anywhere', 'Anywhere'),
    ]
    
    session_id = models.UUIDField(default=uuid.uuid4, unique=True)
    situation = models.CharField(max_length=20, choices=SITUATION_CHOICES)
    concern = models.CharField(max_length=20, choices=CONCERN_CHOICES)
    privacy_level = models.CharField(max_length=20, choices=PRIVACY_CHOICES)
    plan_generated = models.TextField(
        blank=True,
        help_text="JSON of recommended methods"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Decision Hub Sessions'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['created_at', 'concern'])]

    def __str__(self):
        return f"Session {self.session_id}"


# ============================================================
# 2. SERIALIZERS (health/serializers.py)
# ============================================================

from rest_framework import serializers


class PreventionMethodSerializer(serializers.ModelSerializer):
    """
    Serializes PreventionMethod for API responses.
    Includes all necessary info for frontend decision-making.
    """
    class Meta:
        model = PreventionMethod
        fields = [
            'id', 'name', 'category', 'emoji', 'effectiveness',
            'duration', 'cost', 'how_to_use', 'side_effects',
            'requires_clinic', 'is_active'
        ]
        read_only_fields = fields


class CampusClinicSerializer(serializers.ModelSerializer):
    """
    Serializes CampusClinic with all location and service info.
    Frontend uses this for maps and clinic selection.
    """
    services = serializers.SerializerMethodField()
    
    class Meta:
        model = CampusClinic
        fields = [
            'id', 'name', 'address', 'latitude', 'longitude',
            'status', 'hours', 'phone', 'services', 'campus_name'
        ]
        read_only_fields = fields
    
    def get_services(self, obj):
        return [s.name for s in obj.services.all()]


class CommodityTypeSerializer(serializers.ModelSerializer):
    """Simple serializer for commodity types."""
    class Meta:
        model = CommodityType
        fields = ['id', 'name', 'is_free', 'requires_clinic', 'description']
        read_only_fields = fields


class CommodityRequestSerializer(serializers.ModelSerializer):
    """
    Serializes commodity requests (anonymous).
    
    WHY?
    - read_only reference: auto-generated, not user input
    - write_only items: user selects what they want
    - response includes reference + token for tracking
    """
    items = CommodityTypeSerializer(many=True, read_only=True)
    item_ids = serializers.PrimaryKeyRelatedField(
        queryset=CommodityType.objects.all(),
        many=True,
        write_only=True,
        source='items'
    )

    class Meta:
        model = CommodityRequest
        fields = [
            'id', 'reference', 'session_token', 'item_ids', 'items',
            'clinic', 'collection_preference', 'status',
            'notes', 'submitted_at', 'updated_at', 'ready_at'
        ]
        read_only_fields = [
            'reference', 'session_token', 'status',
            'submitted_at', 'updated_at', 'ready_at'
        ]


class DecisionHubSessionSerializer(serializers.ModelSerializer):
    """Records anonymized decision hub usage for analytics."""
    class Meta:
        model = DecisionHubSession
        fields = ['session_id', 'situation', 'concern', 'privacy_level', 'plan_generated', 'created_at']
        read_only_fields = ['session_id', 'created_at']


# ============================================================
# 3. VIEWS (health/views.py)
# ============================================================

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle
from django.utils import timezone
from django.core.cache import cache


class PreventionMethodViewSet(viewsets.ReadOnlyModelViewSet):
    """
    List and retrieve prevention methods (public, heavily cached).
    
    Endpoints:
      GET /api/methods/              - List all
      GET /api/methods/?category=hiv - Filter by category
      GET /api/methods/?q=condom     - Search by name
      GET /api/methods/{id}/         - Detail view
    
    WHY?
    - Readonly (GET only): this is educational content
    - AllowAny: no authentication needed
    - Cached aggressively: changes rarely
    """
    queryset = PreventionMethod.objects.filter(is_active=True).order_by('category', 'name')
    serializer_class = PreventionMethodSerializer
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle]

    def list(self, request, *args, **kwargs):
        # Try cache first
        cache_key = 'prevention_methods_list'
        cached = cache.get(cache_key)
        if cached:
            return Response(cached)
        
        response = super().list(request, *args, **kwargs)
        # Cache for 24 hours (rarely changes)
        cache.set(cache_key, response.data, 86400)
        return response

    def get_queryset(self):
        qs = super().get_queryset()
        
        # Filter by category
        category = self.request.query_params.get('category')
        if category and category in dict(PreventionMethod.CATEGORY_CHOICES):
            qs = qs.filter(category=category)
        
        # Search by name
        query = self.request.query_params.get('q')
        if query:
            qs = qs.filter(name__icontains=query)
        
        return qs


class CampusClinicViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Campus clinic locations with real-time status.
    
    Endpoints:
      GET /api/clinics/                    - List all
      GET /api/clinics/{id}/               - Detail (location, hours, services)
      GET /api/clinics/{id}/status_check/  - Real-time status
    
    WHY?
    - Readonly: admin updates through Django admin
    - Status endpoint: separated because it updates frequently
    - Maps fields (lat/lng): enables navigation
    """
    queryset = CampusClinic.objects.all()
    serializer_class = CampusClinicSerializer
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle]

    @action(detail=True, methods=['get'])
    def status_check(self, request, pk=None):
        """
        Real-time status of clinic queue.
        Updated by clinic staff in admin.
        """
        clinic = self.get_object()
        return Response({
            'id': clinic.id,
            'status': clinic.status,
            'updated_at': clinic.updated_at,
            'current_queue': f"{clinic.status} clinic",
        })


class CommodityRequestViewSet(viewsets.ModelViewSet):
    """
    Handle anonymous commodity requests.
    
    Endpoints:
      POST /api/requests/           - Submit new request
      GET  /api/requests/track/     - Track by ref + token
    
    WHY ANONYMOUS?
    - No authentication required
    - Session token instead of login
    - Reference code for verbal communication
    """
    serializer_class = CommodityRequestSerializer
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle]
    http_method_names = ['post', 'get', 'options']

    def get_queryset(self):
        """Only return requests matching this session token."""
        token = self.request.query_params.get('session_token')
        if token:
            return CommodityRequest.objects.filter(session_token=token)
        return CommodityRequest.objects.none()

    def create(self, request, *args, **kwargs):
        """
        Submit anonymous commodity request.
        
        Body:
          {
            "item_ids": [1, 3, 5],                    # commodity IDs
            "clinic": 2,                               # clinic ID
            "collection_preference": "morning",       # or "afternoon"
            "notes": "allergic to latex"              # optional
          }
        
        Response:
          {
            "reference": "UZ-4231",                   # Share this!
            "session_token": "...",                   # Keep this
            "status": "submitted"
          }
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()
        
        return Response({
            'reference': instance.reference,
            'session_token': str(instance.session_token),
            'status': instance.status,
            'message': f'Request {instance.reference} submitted. Share the code with clinic staff to check status.'
        }, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'])
    def track(self, request):
        """
        Track commodity request status.
        
        Query params:
          ?ref=UZ-4231&token=<session_token>
        
        Response: Full request details (status, updated_at, ready_at)
        """
        reference = request.query_params.get('ref')
        token = request.query_params.get('token')
        
        if not reference or not token:
            return Response(
                {'error': 'Missing ref and/or token parameters'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            req = CommodityRequest.objects.get(
                reference=reference,
                session_token=token
            )
            serializer = self.get_serializer(req)
            return Response(serializer.data)
        except CommodityRequest.DoesNotExist:
            return Response(
                {'error': 'Request not found. Check reference code and session token.'},
                status=status.HTTP_404_NOT_FOUND
            )


class DecisionHubSessionViewSet(viewsets.ModelViewSet):
    """
    Record decision hub usage for analytics (completely anonymous).
    
    POST to record a session, then aggregate data shows:
    - "70% of users concerned about pregnancy"
    - "Peak usage Thursdays 3pm-5pm"
    
    NO PII STORED — Only: situation, concern, privacy context, timestamp.
    """
    serializer_class = DecisionHubSessionSerializer
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle]
    http_method_names = ['post', 'options']

    def create(self, request, *args, **kwargs):
        """Record anonymized decision hub session."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


# ============================================================
# 4. URLS (health/urls.py) — Copy/paste into your app
# ============================================================
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register('methods', views.PreventionMethodViewSet, basename='method')
router.register('clinics', views.CampusClinicViewSet, basename='clinic')
router.register('requests', views.CommodityRequestViewSet, basename='request')
router.register('hub-sessions', views.DecisionHubSessionViewSet, basename='hub-session')

app_name = 'health'
urlpatterns = [path('', include(router.urls))]

# In your main urls.py:
# urlpatterns = [
#     ...
#     path('api/', include('health.urls')),
# ]
"""


# ============================================================
# 5. SETTINGS.PY ADDITIONS — Copy/paste into Django settings
# ============================================================
"""
# Add to INSTALLED_APPS:
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third-party
    'rest_framework',
    'corsheaders',
    
    # Local
    'health',
]

# Add to MIDDLEWARE (corsheaders MUST be first):
MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',  # FIRST!
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# CORS Configuration
CORS_ALLOWED_ORIGINS = [
    "https://student-portal.uz.ac.zw",
    "https://health.uz.ac.zw",
]
CORS_ALLOW_CREDENTIALS = True

# Django REST Framework
REST_FRAMEWORK = {
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/hour',  # Prevent abuse; generous limit
    },
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 50,
}

# Security (for HTTPS/TLS)
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_SECURITY_POLICY = {
    'default-src': ("'self'",),
    'script-src': ("'self'", "'unsafe-inline'", 'cdn.tailwindcss.com'),
    'style-src': ("'self'", "'unsafe-inline'", 'fonts.googleapis.com'),
    'img-src': ("'self'", 'data:'),
    'font-src': ('fonts.gstatic.com',),
    'connect-src': ("'self'",),
}

# Caching (Redis for clinic status, method list)
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/1',
        'OPTIONS': {'CLIENT_CLASS': 'redis.StrictRedis'},
    }
}

# Database (use PostgreSQL in production)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'mascot_health',
        'USER': 'mascot_user',
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': os.getenv('DB_HOST', 'localhost'),
        'PORT': '5432',
    }
}

# Logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': 'mascot_health.log',
        },
    },
    'root': {
        'handlers': ['file'],
        'level': 'INFO',
    },
}
"""


# ============================================================
# 6. ADMIN CONFIGURATION (health/admin.py)
# ============================================================
"""
from django.contrib import admin
from . import models

@admin.register(models.Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['student_code', 'campus', 'stealth_mode', 'created_at']
    readonly_fields = ['student_code', 'created_at']
    search_fields = ['student_code']

@admin.register(models.PreventionMethod)
class PreventionMethodAdmin(admin.ModelAdmin):
    list_display = ['emoji', 'name', 'category', 'effectiveness', 'is_active']
    list_filter = ['category', 'is_active']
    search_fields = ['name']
    fieldsets = (
        ('Basic Info', {'fields': ['name', 'category', 'emoji', 'cost']}),
        ('Medical Details', {'fields': ['effectiveness', 'duration', 'how_to_use', 'side_effects']}),
        ('Metadata', {'fields': ['requires_clinic', 'is_active']}),
    )

@admin.register(models.CampusClinic)
class CampusClinicAdmin(admin.ModelAdmin):
    list_display = ['name', 'campus_name', 'status', 'phone']
    list_filter = ['campus_name', 'status']
    search_fields = ['name', 'address']
    fieldsets = (
        ('Location', {'fields': ['name', 'campus_name', 'address', 'latitude', 'longitude']}),
        ('Contact', {'fields': ['phone', 'hours']}),
        ('Status', {'fields': ['status']}),
        ('Services', {'fields': ['services']}),
    )

@admin.register(models.CommodityType)
class CommodityTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_free', 'requires_clinic']
    list_filter = ['is_free', 'requires_clinic']

@admin.register(models.CommodityRequest)
class CommodityRequestAdmin(admin.ModelAdmin):
    list_display = ['reference', 'clinic', 'status', 'submitted_at', 'ready_at']
    list_filter = ['status', 'clinic', 'submitted_at']
    readonly_fields = ['reference', 'session_token', 'submitted_at', 'updated_at']
    search_fields = ['reference']
    fieldsets = (
        ('Reference', {'fields': ['reference', 'session_token']}),
        ('Request Details', {'fields': ['items', 'clinic', 'collection_preference', 'notes']}),
        ('Status', {'fields': ['status', 'submitted_at', 'updated_at', 'ready_at']}),
    )

@admin.register(models.DecisionHubSession)
class DecisionHubSessionAdmin(admin.ModelAdmin):
    list_display = ['session_id', 'situation', 'concern', 'privacy_level', 'created_at']
    list_filter = ['situation', 'concern', 'privacy_level', 'created_at']
    readonly_fields = ['session_id', 'created_at', 'plan_generated']
"""
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
    body: JSON.stringify(payload)
  });
  return await res.json(); // { reference, session_token }
}

// Track request status
async function trackRequest(reference, token) {
  const res = await fetch(`/api/requests/track/?ref=${reference}&token=${token}`);
  return await res.json();
}
"""
