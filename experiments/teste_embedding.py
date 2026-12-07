from sentence_transformers import SentenceTransformer

# Na primeira vez, baixa o modelo (~2 GB). Depois usa o cache.
modelo = SentenceTransformer("BAAI/bge-m3")

frase = "Comprei um produto pela internet e me arrependi. Posso devolver?"
vetor = modelo.encode(frase)

print("Dimensões do vetor:", vetor.shape)
print("Primeiros 5 valores:", vetor[:5])
print("Limite de tokens do modelo:", modelo.max_seq_length)