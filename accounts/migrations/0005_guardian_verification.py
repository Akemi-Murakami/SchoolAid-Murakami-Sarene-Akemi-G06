                                               

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0004_login_window'),
    ]

    operations = [
        migrations.CreateModel(
            name='GuardianLinkRequest',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('student_number', models.PositiveIntegerField()),
                ('student_name', models.CharField(max_length=150)),
                ('relationship_type', models.CharField(blank=True, choices=[('mother', 'Mother'), ('father', 'Father'), ('guardian', 'Legal Guardian')], max_length=10)),
                ('status', models.CharField(choices=[('pending', 'Pending Verification'), ('verified', 'Verified'), ('rejected', 'Rejected'), ('revoked', 'Revoked')], default='pending', max_length=10)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now, editable=False, null=True)),
                ('verified_at', models.DateTimeField(editable=False, null=True)),
                ('flagged_at', models.DateTimeField(editable=False, null=True)),
                ('revision', models.PositiveIntegerField(default=1)),
                ('guardian', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='student_requests', to=settings.AUTH_USER_MODEL)),
                ('student', models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='guardian_requests', to=settings.AUTH_USER_MODEL)),
                ('verified_by', models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='verified_links', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ('-created_at', '-pk'),
            },
        ),
        migrations.CreateModel(
            name='GuardianLinkEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(choices=[('request', 'Link requested'), ('approve', 'Link approved'), ('reject', 'Request rejected'), ('revoke', 'Link revoked'), ('flag', 'Flagged for review'), ('review', 'Review completed')], max_length=10)),
                ('relationship_type', models.CharField(blank=True, choices=[('mother', 'Mother'), ('father', 'Father'), ('guardian', 'Legal Guardian')], max_length=10)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('actor', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='link_actions', to=settings.AUTH_USER_MODEL)),
                ('link', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='events', to='accounts.guardianlinkrequest')),
            ],
            options={
                'ordering': ('-created_at', '-pk'),
            },
        ),
        migrations.AddConstraint(
            model_name='guardianlinkrequest',
            constraint=models.UniqueConstraint(fields=('guardian', 'student_number'), name='unique_guardian_student_claim'),
        ),
        migrations.AddConstraint(
            model_name='guardianlinkrequest',
            constraint=models.CheckConstraint(condition=models.Q(('student__isnull', True), ('student', models.F('student_number')), _connector='OR'), name='guardian_claim_matches_student'),
        ),
        migrations.AddConstraint(
            model_name='guardianlinkrequest',
            constraint=models.CheckConstraint(condition=models.Q(('status__in', ['pending', 'rejected']), models.Q(('status__in', ['verified', 'revoked']), ('student__isnull', False)), _connector='OR'), name='guardian_requires_matched_student'),
        ),
    ]
