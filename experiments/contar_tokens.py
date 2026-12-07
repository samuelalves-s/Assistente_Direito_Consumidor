import json
from sentence_transformers import SentenceTransformer

modelo = SentenceTransformer("BAAI/bge-m3")
tokenizer = modelo.tokenizer  # o tokenizer que vem junto com o modelo

with open("data/processed/chunks_por_artigo.jsonl", encoding="utf-8") as arquivo:
    chunks = [json.loads(linha) for linha in arquivo]

# Para cada chunk, quantos tokens o texto vira
contagens = []
for chunk in chunks:
    tokens = tokenizer(chunk["texto"])["input_ids"]
    contagens.append((chunk["id"], len(tokens), len(chunk["texto"])))

contagens.sort(key=lambda c: c[1], reverse=True)

print("Os 5 maiores chunks:")
for id_chunk, n_tokens, n_caracteres in contagens[:5]:
    print(f"  {id_chunk:<22} {n_tokens:>5} tokens  ({n_caracteres} caracteres)")

maior = contagens[0][1]
print(f"\nMaior chunk: {maior} tokens | Limite do modelo: {modelo.max_seq_length}")
print("Algum chunk passa do limite?", maior > modelo.max_seq_length)