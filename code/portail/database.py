from sqlalchemy import create_engine, Column, Integer, String, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

# La base est un simple fichier "pam.db" dans le dossier du portail
engine = create_engine("sqlite:///pam.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=True)
    role = Column(String, nullable=False, default="admin")  # admin / auditeur / approbeur


class Target(Base):
    __tablename__ = "targets"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    ip = Column(String, nullable=False)
    protocol = Column(String, nullable=False, default="ssh")
    os = Column(String, default="Linux")

class AccessRule(Base):
    __tablename__ = "access_rules"
    id = Column(Integer, primary_key=True)
    # Une règle vise SOIT un utilisateur précis (user_id), SOIT un rôle entier (role).
    # Les deux sont optionnels ; on en remplit un seul selon le type de règle.
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    role = Column(String, nullable=True)          # ex: "admin" -> tous les admins
    target_id = Column(Integer, ForeignKey("targets.id"), nullable=False)
    user = relationship("User")
    target = relationship("Target")

# Crée le fichier de base et les tables si elles n'existent pas
def init_db():
    Base.metadata.create_all(engine)


if __name__ == "__main__":
    init_db()
    print("Base de données créée : pam.db")
