                                               

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0005_guardian_verification'),
    ]

    operations = [
        migrations.AddField(
            model_name='guardianlinkevent',
            name='notes',
            field=models.CharField(blank=True, max_length=500),
        ),
    ]
