from getpass import getpass

from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create a local reviewer with an interactive password prompt."

    def handle(self, **options):
        User = get_user_model()
        user = User(username=input("Username: ").strip())
        try:
            user.full_clean(exclude=["password"])
            password = getpass("Password: ")
            password_validation.validate_password(password, user)
            if password != getpass("Repeat password: "):
                raise CommandError("Passwords differ.")
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        user.set_password(password)
        user.save()
        self.stdout.write("Local reviewer created.")
