from sqlalchemy import Column, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

engine = create_engine(
    "sqlite:///kernelscope.db", connect_args={"check_same_thread": False}
)
Session = sessionmaker(bind=engine)
Base = declarative_base()

class SampleRow(Base):
    __tablename__ = "samples"
    id = Column(Integer, primary_key=True)
    investigation_id = Column(Integer, index=True)
    ts = Column(Float, index=True)
    pid = Column(Integer, index=True)
    source = Column(String)
    data_json = Column(Text)


class Investigation(Base):
    __tablename__ = "investigations"
    id = Column(Integer, primary_key=True)
    pid = Column(Integer)
    started_at = Column(Float)
    ended_at = Column(Float, nullable=True)


def init_db():
    Base.metadata.create_all(engine)