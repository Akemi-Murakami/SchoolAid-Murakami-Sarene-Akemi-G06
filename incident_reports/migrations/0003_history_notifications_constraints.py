                                               

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('campus_safety', '0003_alter_building_options'),
        ('incident_reports', '0002_announcement_emergencycontact_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Notification',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(choices=[('new', 'New emergency report'), ('status', 'Report status changed'), ('access', 'Responder access approved'), ('news', 'School announcement')], max_length=10)),
                ('status', models.CharField(blank=True, choices=[('pending', 'Pending'), ('responding', 'Responding'), ('resolved', 'Resolved')], max_length=10)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('read_at', models.DateTimeField(blank=True, null=True)),
            ],
            options={
                'ordering': ('-created_at', '-pk'),
            },
        ),
        migrations.CreateModel(
            name='ReportStatusHistory',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('previous_status', models.CharField(choices=[('pending', 'Pending'), ('responding', 'Responding'), ('resolved', 'Resolved')], max_length=10)),
                ('new_status', models.CharField(choices=[('pending', 'Pending'), ('responding', 'Responding'), ('resolved', 'Resolved')], max_length=10)),
                ('updated_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'ordering': ('updated_at', 'pk'),
            },
        ),
        migrations.AddConstraint(
            model_name='report',
            constraint=models.CheckConstraint(condition=models.Q(('emergency_type__in', ['medical', 'fire', 'natural_disaster', 'security', 'other'])), name='report_valid_type'),
        ),
        migrations.AddConstraint(
            model_name='report',
            constraint=models.CheckConstraint(condition=models.Q(('status__in', ['pending', 'responding', 'resolved'])), name='report_valid_status'),
        ),
        migrations.AddField(
            model_name='notification',
            name='announcement',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to='incident_reports.announcement'),
        ),
        migrations.AddField(
            model_name='notification',
            name='recipient',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='notifications', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='notification',
            name='report',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to='incident_reports.report'),
        ),
        migrations.AddField(
            model_name='reportstatushistory',
            name='report',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='history', to='incident_reports.report'),
        ),
        migrations.AddField(
            model_name='reportstatushistory',
            name='updated_by',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddIndex(
            model_name='notification',
            index=models.Index(fields=['recipient', 'read_at'], name='recipient_unread'),
        ),
        migrations.AddConstraint(
            model_name='reportstatushistory',
            constraint=models.UniqueConstraint(fields=('report', 'new_status'), name='unique_report_stage'),
        ),
        migrations.AddConstraint(
            model_name='reportstatushistory',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('new_status', 'responding'), ('previous_status', 'pending')), models.Q(('new_status', 'resolved'), ('previous_status', 'responding')), _connector='OR'), name='valid_report_transition'),
        ),
    ]
