import re

from django import forms

from .models import Building


class StatusForm(forms.Form):
    status = forms.ChoiceField(label="Safety status", choices=Building.Status.choices)


def parse_rooms(value):
    rooms = []
    seen = set()
    if not value.strip():
        return rooms
    for part in value.split(","):
        label = part.strip()
        match = re.fullmatch(r"([0-9]{1,6})\s*[-\u2013]\s*([0-9]{1,6})", label)
        if match:
            start, end = map(int, match.groups())
            if start > end or end - start >= 200:
                raise forms.ValidationError("Use increasing ranges with up to 200 rooms.")
            entries = [str(number) for number in range(start, end + 1)]
        else:
            entries = [label]
        for room in entries:
            if not room or len(room) > 30 or room.casefold() in seen or len(rooms) >= 200:
                raise forms.ValidationError("List up to 200 unique room labels of 1 to 30 characters per floor.")
            seen.add(room.casefold())
            rooms.append(room)
    return rooms


class BuildingForm(forms.ModelForm):
    directory = forms.CharField(
        label="Floors and confirmed rooms", required=False, widget=forms.Textarea(attrs={"rows": 6}),
        help_text="One floor per line. Use a floor number, then a colon and comma-separated rooms or ranges. "
                  "For example, 2: 201-207. Leave the space after the colon empty for manual room entry.",
    )
    unplaced = forms.CharField(
        label="Named rooms with an unconfirmed floor", required=False,
        help_text="Separate confirmed names with commas. Leave both room fields empty for a standalone area.",
    )

    class Meta:
        model = Building
        fields = ("name", "is_area")
        labels = {"name": "Building or campus area"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial["directory"] = "\n".join(
            f"{floor}: {', '.join(rooms)}" for floor, rooms in self.instance.floor_groups if floor
        )
        self.initial["unplaced"] = ", ".join(self.instance.floors.get("", []))

    def clean_name(self):
        name = self.cleaned_data["name"]
        if Building.objects.exclude(pk=self.instance.pk).filter(name__iexact=name).exists():
            raise forms.ValidationError("A location with that name already exists.")
        return name

    def clean_directory(self):
        result = {}
        for line in self.cleaned_data["directory"].splitlines():
            if not line.strip():
                continue
            floor, sep, values = line.partition(":")
            floor = floor.strip()
            if not sep or not re.fullmatch(r"[1-9][0-9]?", floor) or floor in result:
                raise forms.ValidationError("Use each floor number once, followed by a colon.")
            result[floor] = parse_rooms(values)
        return result

    def clean_unplaced(self):
        return parse_rooms(self.cleaned_data["unplaced"])

    def clean(self):
        data = super().clean()
        if "directory" not in data or "unplaced" not in data:
            return data
        floors = data["directory"]
        if data.get("is_area") and (floors or data["unplaced"]):
            raise forms.ValidationError("A standalone area cannot also have a room directory.")
        if data["unplaced"]:
            floors[""] = data["unplaced"]
        if not data.get("is_area") and not floors:
            self.add_error("directory", "Enter at least one floor or named room, or select standalone area.")
        self.instance.floors = floors
        return data
