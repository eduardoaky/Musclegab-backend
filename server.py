from fastapi import FastAPI, APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import os, re

MONGO_URL = os.environ.get("MONGO_URL")
DB_NAME = os.environ.get("DB_NAME", "musclegab")
client = AsyncIOMotorClient(MONGO_URL) if MONGO_URL else None
db = client[DB_NAME] if client else None

app = FastAPI()
api = APIRouter(prefix="/api")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class Exercise(BaseModel):
    id: str
    nome: str
    grupo: str
    equipamento: str
    nivel: str
    youtubeId: str
    descricao: str
    passos: List[str]

class RoutineItem(BaseModel):
    exerciseId: str
    sets: int
    reps: int

class ProgressEntry(BaseModel):
    clientId: str
    exerciseId: str
    date: datetime
    sets: int
    reps: int
    done: bool = True

SEED = [
    {"id":"supino-reto","nome":"Supino Reto","grupo":"peito","equipamento":"Barra","nivel":"Intermediário","youtubeId":"rT7DgCr-3pg","descricao":"O supino reto é um exercício composto.","passos":["Deite-se no banco","Segure a barra","Desça a barra","Empurre a barra"]},
    {"id":"agachamento-livre","nome":"Agachamento Livre","grupo":"pernas","equipamento":"Barra","nivel":"Intermediário","youtubeId":"U3HlEF_E9fo","descricao":"Agachamento trabalha quadríceps, glúteos e core.","passos":["Posicione a barra","Pés na largura","Desça o quadril","Suba estendendo"]},
    {"id":"remada-curvada","nome":"Remada Curvada","grupo":"costas","equipamento":"Barra","nivel":"Intermediário","youtubeId":"vT2GjY_Umpw","descricao":"Remada curvada foca dorsais e romboides.","passos":["Flexione joelhos","Pegada pronada","Puxe a barra","Desça controlando"]},
    {"id":"desenvolvimento-halteres","nome":"Desenvolvimento com Halteres","grupo":"ombros","equipamento":"Halteres","nivel":"Iniciante","youtubeId":"qEwKCR5JCog","descricao":"Trabalha deltoide anterior e medial.","passos":["Sente-se","Eleve halteres","Estenda cotovelos","Desça controlando"]},
    {"id":"rosca-direta","nome":"Rosca Direta","grupo":"biceps","equipamento":"Barra","nivel":"Iniciante","youtubeId":"ykJmrZ5v0Oo","descricao":"Isola bíceps braquial.","passos":["Pegada supinada","Flexione cotovelos","Desça controlando"]},
    {"id":"triceps-testa","nome":"Tríceps Testa","grupo":"triceps","equipamento":"Barra","nivel":"Intermediário","youtubeId":"ir5PsbniVSc","descricao":"Enfatiza cabeça longa do tríceps.","passos":["Deite-se","Flexione cotovelos","Estenda novamente"]},
    {"id":"prancha","nome":"Prancha","grupo":"core","equipamento":"Peso corporal","nivel":"Iniciante","youtubeId":"BQu26ABuVS0","descricao":"Fortalece abdômen e lombar.","passos":["Apoie antebraços","Corpo alinhado","Respire"]},
    {"id":"afundo-halteres","nome":"Afundo com Halteres","grupo":"pernas","equipamento":"Halteres","nivel":"Intermediário","youtubeId":"QOVaHwm-Q6U","descricao":"Afundo unilateral trabalha equilíbrio.","passos":["Passo à frente","Desça até joelho","Empurre o pé"]},
    {"id":"puxada-frente","nome":"Puxada na Frente","grupo":"costas","equipamento":"Máquina","nivel":"Iniciante","youtubeId":"CAwf7n6Luuc","descricao":"Puxada frontal em máquina.","passos":["Pegada pronada","Puxe ao peito","Suba controlando"]},
    {"id":"burpee","nome":"Burpee","grupo":"cardio","equipamento":"Peso corporal","nivel":"Avançado","youtubeId":"TU8QYVW0gDU","descricao":"Exercício metabólico completo.","passos":["Agache","Flexão","Salte"]},
]

CATEGORIES = [
    {"id":"peito","name":"Peito"},
    {"id":"costas","name":"Costas"},
    {"id":"pernas","name":"Pernas"},
    {"id":"ombros","name":"Ombros"},
    {"id":"biceps","name":"Bíceps"},
    {"id":"triceps","name":"Tríceps"},
    {"id":"core","name":"Core"},
    {"id":"cardio","name":"Cardio"}
]

EQUIP = ["Peso corporal","Halteres","Barra","Máquina","Kettlebell","Cabo"]
NIVEIS = ["Iniciante","Intermediário","Avançado"]

async def seed():
    if not db:
        return
    if await db.exercises.estimated_document_count() == 0:
        await db.exercises.insert_many(SEED)
    await db.routines.create_index("client_id")
    await db.progress.create_index("client_id")

@api.get("/health")
async def health():
    return {"status":"ok","time":datetime.utcnow().isoformat()}

@api.get("/meta")
async def meta():
    return {"categories":CATEGORIES, "equipamentos":EQUIP, "niveis":NIVEIS}

@api.get("/exercises", response_model=List[Exercise])
async def list_ex(q: Optional[str]=None, grupo: Optional[str]=None, equipamento: Optional[str]=None, nivel: Optional[str]=None, limit: int = 100):
    await seed()
    filt: Dict[str, Any] = {}
    if grupo:
        filt["grupo"] = grupo
    if equipamento:
        filt["equipamento"] = equipamento
    if nivel:
        filt["nivel"] = nivel
    if q:
        rx = re.compile(re.escape(q), re.IGNORECASE)
        filt["$or"] = [{"nome": rx}, {"descricao": rx}]
    docs = await db.exercises.find(filt).limit(limit).to_list(length=limit)
    return [Exercise(**d) for d in docs]

@api.get("/exercises/{eid}", response_model=Exercise)
async def get_ex(eid: str):
    await seed()
    d = await db.exercises.find_one({"id": eid})
    if not d:
        raise HTTPException(404, "Exercício não encontrado")
    return Exercise(**d)

@api.get("/routines")
async def get_routine(clientId: str):
    d = await db.routines.find_one({"client_id": clientId})
    return {"items": d.get("items", []) if d else []}

class RoutineUp(BaseModel):
    clientId: str
    exerciseId: str
    sets: int
    reps: int

@api.post("/routines/items")
async def upsert_item(body: RoutineUp):
    d = await db.routines.find_one({"client_id": body.clientId}) or {"client_id": body.clientId, "items": []}
    items = d.get("items", [])
    for it in items:
        if it.get("exerciseId")==body.exerciseId:
            it["sets"]=body.sets
            it["reps"]=body.reps
            break
    else:
        items.append({"exerciseId": body.exerciseId, "sets": body.sets, "reps": body.reps})
    await db.routines.update_one({"client_id": body.clientId},{"$set":{"items":items}}, upsert=True)
    return {"items": items}

@api.delete("/routines/items/{eid}")
async def del_item(eid: str, clientId: str):
    d = await db.routines.find_one({"client_id": clientId}) or {"items":[]}
    items = [i for i in d.get("items",[]) if i.get("exerciseId")!=eid]
    await db.routines.update_one({"client_id": clientId},{"$set":{"items":items}}, upsert=True)
    return {"items": items}

@api.post("/progress")
async def progress(p: ProgressEntry):
    await db.progress.insert_one({
        "client_id": p.clientId,
        "exerciseId": p.exerciseId,
        "date": p.date,
        "sets": p.sets,
        "reps": p.reps,
        "done": p.done
    })
    return {"ok": True}

@api.get("/progress")
async def list_progress(clientId: str, from_: Optional[str]=Query(None, alias="from"), to: Optional[str]=None):
    filt={"client_id":clientId}
    if from_ or to:
        start = datetime.fromisoformat(from_) if from_ else datetime.utcnow()-timedelta(days=30)
        end = datetime.fromisoformat(to) if to else datetime.utcnow()
        filt["date"]={"$gte":start,"$lte":end}
    docs = await db.progress.find(filt).sort("date",1).to_list(1000)
    for d in docs:
        d.pop("_id", None)
        if isinstance(d.get("date"), datetime):
            d["date"] = d["date"].isoformat()
    return docs

@api.get("/")
async def root():
    return {"message":"Hello World"}

app.include_router(api)
