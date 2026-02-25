from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone

User = get_user_model()


class ServiceCategory(models.Model):
    """Service category model"""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.ImageField(upload_to='category_icons/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'service_categories'
        verbose_name_plural = 'Service Categories'
        ordering = ['name']
    
    def __str__(self):
        return self.name


class Provider(models.Model):
    """Service provider profile"""
    
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('suspended', 'Suspended'),
    )
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='provider_profile')
    business_name = models.CharField(max_length=255)
    bio = models.TextField(blank=True)
    cover_image = models.ImageField(upload_to='provider_covers/', blank=True, null=True)
    categories = models.ManyToManyField(ServiceCategory, related_name='providers')
    experience_years = models.PositiveIntegerField(default=0)
    hourly_rate = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    
    # Location
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Verification
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    id_document = models.FileField(upload_to='provider_documents/', blank=True, null=True)
    certifications = models.FileField(upload_to='provider_certifications/', blank=True, null=True)
    
    # Ratings
    average_rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(0), MaxValueValidator(5)]
    )
    total_reviews = models.PositiveIntegerField(default=0)
    
    # Stats
    total_bookings = models.PositiveIntegerField(default=0)
    completed_bookings = models.PositiveIntegerField(default=0)
    
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'providers'
        ordering = ['-average_rating', '-created_at']
    
    def __str__(self):
        user_identifier = self.user.email or self.user.phone or f"User #{self.user.pk}"
        return f"{self.business_name} - {user_identifier}"
    
    @property
    def completion_rate(self):
        if self.total_bookings == 0:
            return 0
        return (self.completed_bookings / self.total_bookings) * 100


class ProviderAvailability(models.Model):
    """Provider availability schedule"""
    
    DAYS_OF_WEEK = (
        (0, 'Monday'),
        (1, 'Tuesday'),
        (2, 'Wednesday'),
        (3, 'Thursday'),
        (4, 'Friday'),
        (5, 'Saturday'),
        (6, 'Sunday'),
    )
    
    provider = models.ForeignKey(Provider, on_delete=models.CASCADE, related_name='availability')
    day_of_week = models.IntegerField(choices=DAYS_OF_WEEK)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_available = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'provider_availability'
        unique_together = ['provider', 'day_of_week', 'start_time']
        ordering = ['day_of_week', 'start_time']
    
    def __str__(self):
        return f"{self.provider.business_name} - {self.get_day_of_week_display()} ({self.start_time}-{self.end_time})"


class ProviderPortfolio(models.Model):
    """Provider portfolio/work samples"""
    provider = models.ForeignKey(Provider, on_delete=models.CASCADE, related_name='portfolio')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='portfolio/')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'provider_portfolio'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.provider.business_name} - {self.title}"


# ============================================================================
# NEW MODELS FOR PROVIDER & USER ROLE SEPARATION SYSTEM
# ============================================================================

class ProviderProfile(models.Model):
    """
    New Provider Profile - Simplified profile for approved providers
    This is separate from the old Provider model for the new role-based system
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='new_provider_profile')
    business_name = models.CharField(max_length=255, blank=True)
    service_category = models.CharField(max_length=100, blank=True)
    bio = models.TextField(blank=True)
    profile_image = models.URLField(max_length=500, blank=True, null=True)
    verified = models.BooleanField(default=False)
    
    # Rating & Reviews
    rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(0), MaxValueValidator(5)]
    )
    total_reviews = models.PositiveIntegerField(default=0)
    
    # Earnings & Stats
    total_earnings = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    total_services = models.PositiveIntegerField(default=0)
    total_completed_orders = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'provider_profiles'
        ordering = ['-rating', '-created_at']
    
    def __str__(self):
        return f"{self.business_name or self.user.full_name} - Provider Profile"


class ServicePost(models.Model):
    """
    Available provider positions/jobs
    Users can apply to become providers for these service categories
    """
    title = models.CharField(max_length=255)
    category = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    required_skills = models.TextField(blank=True)
    qualifications = models.TextField(blank=True)
    experience_requirements = models.TextField(blank=True)
    location = models.CharField(max_length=255, blank=True)
    service_area = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    positions_available = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'service_posts'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.category}"


class ProviderApplication(models.Model):
    """
    Provider application submissions
    Users apply through these to become providers
    """
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='provider_applications')
    service_post = models.ForeignKey(ServicePost, on_delete=models.CASCADE, related_name='applications')
    
    # Application Details
    full_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20)
    email = models.EmailField()
    skills = models.TextField(blank=True)
    experience = models.TextField(blank=True)
    qualifications = models.TextField(blank=True)
    location = models.CharField(max_length=255, blank=True)
    service_area = models.CharField(max_length=255, blank=True)
    documents = models.JSONField(default=list, blank=True)  # Array of document URLs
    
    # Status & Review
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    admin_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_applications'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'provider_applications'
        ordering = ['-created_at']
        unique_together = ['user', 'service_post']  # One application per user per service post
    
    def __str__(self):
        return f"{self.full_name} - {self.service_post.title} ({self.status})"


class ProviderService(models.Model):
    """
    Services offered by providers
    Providers create these to advertise their services
    """
    PRICING_TYPE_CHOICES = (
        ('fixed', 'Fixed Price'),
        ('hourly', 'Hourly Rate'),
    )
    
    provider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='provider_services')
    service_name = models.CharField(max_length=255)
    category = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    pricing_type = models.CharField(max_length=20, choices=PRICING_TYPE_CHOICES, default='fixed')
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    estimated_delivery_time = models.CharField(max_length=100, blank=True)  # e.g., "2 hours", "1 day"
    tags = models.JSONField(default=list, blank=True)
    images = models.JSONField(default=list, blank=True)  # Array of image URLs
    is_active = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'provider_services'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.service_name} by {self.provider.full_name}"

