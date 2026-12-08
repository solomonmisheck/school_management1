from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Admin"
    DEPUTY = "deputy", "Deputy head teacher"
    TEACHER = "teacher", "Teacher"
    BURSAR = "bursar", "Bursar"
    PARENT = "parent", "Parent"
    STUDENT = "student", "Student"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("role", Role.STUDENT)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra["role"] = Role.ADMIN
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    """One account per person. The role decides what they can see and do."""

    username = None
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    phone = models.CharField(max_length=20, blank=True, help_text="e.g. 0712 345 678")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        ordering = ["first_name", "last_name"]

    def save(self, *args, **kwargs):
        # Admins manage school setup through the built-in setup panel.
        self.is_staff = self.role == Role.ADMIN
        self.is_superuser = self.role == Role.ADMIN
        super().save(*args, **kwargs)

    def __str__(self):
        return self.get_full_name() or self.email

    @property
    def is_admin(self):
        return self.role == Role.ADMIN

    @property
    def is_deputy(self):
        return self.role == Role.DEPUTY

    @property
    def is_teacher(self):
        return self.role == Role.TEACHER

    @property
    def can_edit_fees(self):
        return self.role in FEE_EDITORS

    @property
    def can_view_fees(self):
        return self.role in FEE_VIEWERS


    @property
    def is_bursar(self):
        return self.role == Role.BURSAR

    @property
    def is_parent(self):
        return self.role == Role.PARENT

    @property
    def is_student(self):
        return self.role == Role.STUDENT


# Roles that teach classes (deputies teach too).
TEACHING_ROLES = (Role.TEACHER, Role.DEPUTY)
# Roles that see every class and learner.
SCHOOL_WIDE = (Role.ADMIN, Role.DEPUTY)
FEE_EDITORS = (Role.ADMIN, Role.BURSAR)
FEE_VIEWERS = (Role.ADMIN, Role.BURSAR, Role.DEPUTY, Role.TEACHER)
