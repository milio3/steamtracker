from datetime import datetime

class Base:
    pass

# Helper para usar hora local en SQLAlchemy
def get_local_now():
    return datetime.now()
