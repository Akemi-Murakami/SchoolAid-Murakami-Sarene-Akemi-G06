                                               

from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='Building',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True)),
                ('status', models.CharField(choices=[('safe', 'Safe'), ('caution', 'Caution'), ('unsafe', 'Unsafe'), ('unverified', 'Unverified')], default='unverified', max_length=10)),
                ('updated_at', models.DateTimeField(blank=True, null=True)),
            ],
            options={
                'ordering': ('pk',),
                'constraints': [models.CheckConstraint(condition=models.Q(('status__in', ['safe', 'caution', 'unsafe', 'unverified'])), name='campus_safety_valid_status')],
            },
        ),
    ]
