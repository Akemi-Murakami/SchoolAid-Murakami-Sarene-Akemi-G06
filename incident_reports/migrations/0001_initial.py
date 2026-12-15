                                               

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('campus_safety', '0003_alter_building_options'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Report',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('emergency_type', models.CharField(choices=[('medical', 'Medical Emergency'), ('fire', 'Fire'), ('natural_disaster', 'Natural Disaster'), ('security', 'Security Threat'), ('other', 'Other')], max_length=20)),
                ('floor', models.CharField(max_length=30)),
                ('room', models.CharField(max_length=30, verbose_name='Room number')),
                ('description', models.TextField(max_length=2000)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('status', models.CharField(choices=[('pending', 'Pending'), ('responding', 'Responding'), ('resolved', 'Resolved')], default='pending', max_length=10)),
                ('submission_id', models.UUIDField(editable=False)),
                ('building', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='campus_safety.building')),
                ('reporter', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ('-created_at', '-pk'),
                'permissions': [('respond_to_report', 'Can respond to emergency reports')],
                'constraints': [models.UniqueConstraint(fields=('reporter', 'submission_id'), name='unique_report_submission')],
            },
        ),
    ]
