from django.contrib.auth.models import User
from django.db import models


class Chat(models.Model):
    LANG_CHOICES = [
        ('en', 'English'),
        ('hi', 'Hindi'),
        ('mr', 'Marathi'),
    ]

    cm_user = models.ForeignKey(User, on_delete=models.CASCADE)
    cm_message = models.TextField()
    cm_response = models.TextField()
    language = models.CharField(max_length=5, choices=LANG_CHOICES, default='en')
    predicted_stream = models.CharField(max_length=30, blank=True)
    uploaded_image = models.ImageField(upload_to='desagent_uploads/', null=True, blank=True)
    cm_created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['cm_created_at']

    def __str__(self):
        return f'{self.cm_user.username} ({self.language}): {self.cm_message[:40]}'
