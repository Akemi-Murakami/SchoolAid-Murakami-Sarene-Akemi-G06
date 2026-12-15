                                               

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('incident_reports', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Announcement',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('message', models.TextField(max_length=2000)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'ordering': ('-created_at', '-pk'),
            },
        ),
        migrations.CreateModel(
            name='EmergencyContact',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('department', models.CharField(choices=[('clinic', 'School Clinic'), ('nurse', 'School Nurse'), ('security', 'School Security'), ('admin', 'School Administration'), ('local', 'Local Emergency Services'), ('fire', 'Fire Department')], max_length=12)),
                ('name', models.CharField(max_length=150, verbose_name='Contact name')),
                ('phone', models.CharField(max_length=30, verbose_name='Phone number')),
                ('availability', models.CharField(max_length=150)),
            ],
        ),
        migrations.AddField(
            model_name='report',
            name='affected_student',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='involved_reports', to=settings.AUTH_USER_MODEL),
        ),
    ]
