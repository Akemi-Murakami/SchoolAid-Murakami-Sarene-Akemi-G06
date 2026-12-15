                                               

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_supported_roles'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='linked_students',
            field=models.ManyToManyField(blank=True, related_name='guardians', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='user',
            name='monitored_reporters',
            field=models.ManyToManyField(blank=True, related_name='monitoring_teachers', to=settings.AUTH_USER_MODEL),
        ),
    ]
