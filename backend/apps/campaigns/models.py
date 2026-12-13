from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class Category(models.TextChoices):
    EDUCATION = "education", "Éducation"
    HEALTH = "sante", "Santé"
    CHILDHOOD = "enfance", "Enfance"
    SOLIDARITY = "solidarite", "Solidarité"
    LOCAL_DEV = "developpement_local", "Développement local"


class Campaign(models.Model):
    """Une action caritative avec sa propre collecte (séparation financière stricte)."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        PUBLISHED = "published", "Publiée"
        CLOSED = "closed", "Clôturée"

    title = models.CharField("titre", max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    location = models.CharField("localité", max_length=120)
    category = models.CharField(max_length=30, choices=Category.choices, default=Category.SOLIDARITY)
    summary = models.CharField("accroche", max_length=300, blank=True)
    description = models.TextField("présentation de l'action", blank=True)
    needs = models.TextField("besoins identifiés", blank=True)
    beneficiaries_count = models.PositiveIntegerField("bénéficiaires prévus", null=True, blank=True)
    goal_amount = models.PositiveBigIntegerField("objectif (FCFA)", default=0)
    event_date = models.DateField("date de l'action", null=True, blank=True)
    cover_image = models.ImageField(upload_to="campaigns/", null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    accepts_contributions = models.BooleanField("collecte ouverte", default=True)
    is_featured = models.BooleanField("mise en avant", default=False)
    display_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_order", "-created_at"]
        verbose_name = "campagne"

    def __str__(self):
        return f"{self.title} ({self.location})"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(f"{self.title}-{self.location}")[:200] or "campagne"
            slug, i = base, 2
            while Campaign.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, i = f"{base}-{i}", i + 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def is_open(self):
        return self.status == self.Status.PUBLISHED and self.accepts_contributions


class Milestone(models.Model):
    """Palier financier : se débloque quand le montant collecté validé atteint le seuil."""

    class Status(models.TextChoices):
        LOCKED = "locked", "À débloquer"
        UNLOCKED = "unlocked", "Débloqué"
        IN_PROGRESS = "in_progress", "En cours de réalisation"
        DONE = "done", "Réalisé"

    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="milestones")
    title = models.CharField("réalisation", max_length=200)
    description = models.TextField(blank=True)
    threshold_amount = models.PositiveBigIntegerField("seuil cumulé (FCFA)")
    image = models.ImageField(upload_to="milestones/", null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.LOCKED)
    unlocked_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["campaign", "threshold_amount"]
        unique_together = [("campaign", "threshold_amount")]
        verbose_name = "palier"

    def __str__(self):
        return f"{self.campaign.title} – {self.title} ({self.threshold_amount} FCFA)"

    def set_status(self, status):
        now = timezone.now()
        self.status = status
        if status == self.Status.UNLOCKED and not self.unlocked_at:
            self.unlocked_at = now
        elif status == self.Status.IN_PROGRESS:
            self.unlocked_at = self.unlocked_at or now
            self.started_at = self.started_at or now
        elif status == self.Status.DONE:
            self.unlocked_at = self.unlocked_at or now
            self.started_at = self.started_at or now
            self.completed_at = self.completed_at or now


class NewsPost(models.Model):
    """Journal des réalisations / actualités. Chaque publication indique sa campagne."""

    class Kind(models.TextChoices):
        NEWS = "news", "Actualité"
        DONATION = "donation", "Don acquis"
        MILESTONE = "milestone", "Étape franchie"
        PREPARATION = "preparation", "Activité préparatoire"
        DISTRIBUTION = "distribution", "Distribution"
        REPORT = "report", "Compte rendu d'intervention"

    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="posts", null=True, blank=True,
                                 help_text="Vide = actualité générale de la plateforme")
    milestone = models.ForeignKey(Milestone, on_delete=models.SET_NULL, null=True, blank=True, related_name="posts")
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.NEWS)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    cover_image = models.ImageField(upload_to="posts/", null=True, blank=True)
    shows_minors = models.BooleanField("contient des images d'enfants", default=False)
    minors_consent_confirmed = models.BooleanField("autorisations obtenues", default=False)
    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]
        verbose_name = "publication"

    def __str__(self):
        return self.title


class NewsImage(models.Model):
    post = models.ForeignKey(NewsPost, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="posts/")
    caption = models.CharField(max_length=255, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
