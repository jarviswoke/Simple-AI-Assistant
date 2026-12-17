import os 
import json
import numpy
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

#folder where this script lives, used to resolve relative paths from .env
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

#read a path from .env and make it absolute
#a relative path is resolved from this script's folder, NOT from the folder the terminal is in
def env_path(name):
    value = os.getenv(name)
    if not value:
        raise SystemExit(f"{name} is not set in .env")
    if os.path.isabs(value):
        return value
    return os.path.abspath(os.path.join(BASE_DIR, value))

EMBED_MODEL=os.getenv("EMBED_MODEL")
KB_FOLDER=env_path("KB_FOLDER")
VECTOR_STORE_FILE=env_path("VECTOR_STORE_FILE")

#get the embeddign of the text from the embeddign model
def get_embedding(text):
    response = client.embeddings.create(
        model=EMBED_MODEL,
        input=text,
    )
    return response.data[0].embedding

#cosine similarity between two vectors
def cosine_similarity(A,B):
    dot_prod = numpy.dot(A,B)
    norm_a = numpy.linalg.norm(A)
    norm_b = numpy.linalg.norm(B)
    return dot_prod / (norm_a * norm_b)

#load the documents
def load_documents(folder=KB_FOLDER):
    documents = []

    for filename in sorted(os.listdir(folder)):
        if not filename.endswith(".txt"):
            continue

        path = os.path.join(folder, filename)
        with open(path, "r", encoding="utf-8") as f:
            documents.append(
                {
                    "source": filename,
                    "text":f.read()
               }
            )
    return documents

#Add embeddings in the chunks
def add_embeddings(chunks):
    for chunk in chunks:
        vector  = get_embedding(chunk["text"])
        chunk["vector"] = vector

    return chunks

#search method to search the top_k chunks for a user_query
def search(query, chunks, top_k=3):
    query_vecctor = get_embedding(query)

    results = []
    for chunk in chunks:
        score = cosine_similarity(query_vecctor, chunk["vector"])
        results.append(
            {
                "score" : float(score),
                "source" : chunk["source"],
                "chunk_id" : chunk["chunk_id"],
                "text" : chunk["text"],
                "size" : len(chunk["text"])
            }
        )

    results.sort(key=lambda rec: rec["score"], reverse=True)
    return results[:top_k]

#testing method
def test(user_query, chunks, top_k=3):
    print(f"\nUser Query: {user_query}\n")

    results = search(user_query, chunks, top_k)
    for r in results:
        print(f" {r['score']:.2f} - {r['source']} - {r['size']} characters")
        print(f"    {r['text']}\n")

#take one file and create multiple chunks from it 
#one section = one chunk
def chunk_document(document):
    chunks = []

    chunk_id = 0
    for part in document["text"].split("\n\n"):
        part = part.strip()
        if part:
            chunks.append(
                {
                    "source" : document["source"],
                    "chunk_id": chunk_id,
                    "text" : part
                }
            )
            chunk_id += 1

    return chunks

def create_chunks():
    documents = load_documents()
    chunks = []
    for document in documents:
        chunks.extend(chunk_document(document))

    return chunks

def save_vector_store(chunks):
    #open(..., "w") creates the file but NOT its folder, so create the folder first
    os.makedirs(os.path.dirname(VECTOR_STORE_FILE), exist_ok=True)

    with open(VECTOR_STORE_FILE, "w", encoding="utf-8") as f:
        json.dump(chunks, f, indent=4)


def load_vector_store():
    with open(VECTOR_STORE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

#lets start testing
if os.path.exists(VECTOR_STORE_FILE):
    chunks = load_vector_store()
    print(f"Loaded {len(chunks)} chunks from the vector store file {VECTOR_STORE_FILE}")
else:
    chunks = create_chunks()
    chunks = add_embeddings(chunks)
    save_vector_store(chunks)
    print(f"Created and embedded {len(chunks)} chunks and saved to the vector store file {VECTOR_STORE_FILE}")

user_query = "What are teh benefits of maternity leave ?"
test(user_query, chunks, 3)