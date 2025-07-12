from sqlalchemy import select

from bot.db.repos.base import BaseRepository
from bot.db.models import UsersOrm
from bot.db.repos.mappers.mappers import UserDataMapper

class UsersRepository(BaseRepository):
    model = UsersOrm
    mapper = UserDataMapper