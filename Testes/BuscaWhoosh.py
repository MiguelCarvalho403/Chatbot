import os
import json
import nltk
from nltk.stem.rslp import RSLPStemmer

from whoosh.index import create_in, open_dir, exists_in
from whoosh.fields import Schema, ID, TEXT
from whoosh.analysis import RegexTokenizer, LowercaseFilter, Filter
from whoosh.qparser import MultifieldParser, OrGroup

nltk.download('rslp', quiet=True)


# 1. Pipeline de Texto com Stemmer em Português
class PortugueseStemFilter(Filter):
    def __init__(self):
        self.stemmer = RSLPStemmer()

    def __call__(self, tokens):
        for t in tokens:
            t.text = self.stemmer.stem(t.text)
            yield t


pt_analyzer = RegexTokenizer() | LowercaseFilter() | PortugueseStemFilter()

# 2. Schema com pesos (Tags > Título > Descrição)
schema = Schema(
    id=ID(stored=True, unique=True),
    titulo=TEXT(analyzer=pt_analyzer, field_boost=2.0, stored=True),
    tags=TEXT(analyzer=pt_analyzer, field_boost=3.0),
    descricao=TEXT(analyzer=pt_analyzer, field_boost=1.0)
)

INDEX_DIR = "index_dir"


def get_or_create_index():
    if not os.path.exists(INDEX_DIR):
        os.makedirs(INDEX_DIR)
    if exists_in(INDEX_DIR):
        return open_dir(INDEX_DIR)
    return create_in(INDEX_DIR, schema)


# 3. Indexação do arquivo JSON
def index_file(file_path: str):
    ix = get_or_create_index()
    writer = ix.writer()

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for doc_id, doc in data.items():
        # Trata tags (seja lista de dicts ou lista de strings)
        raw_tags = doc.get("tags") or []
        tags_list = [
            t["name"] if isinstance(t, dict) and t.get("name") else t
            for t in raw_tags if t
        ]

        writer.add_document(
            id=str(doc.get("id", doc_id)),
            titulo=doc.get("titulo") or "",
            tags=" ".join(tags_list),
            descricao=doc.get("descricao") or ""
        )

    writer.commit()
    print(f"Indexação concluída: {len(data)} documentos adicionados.")


# 4. Função de Busca para o Chatbot
def search(query_str: str, top_k: int = 5):
    ix = get_or_create_index()

    with ix.searcher() as searcher:
        # OrGroup(0.7): Retorna se bater qualquer termo, mas prioriza quem tiver mais termos
        parser = MultifieldParser(
            ["tags", "titulo", "descricao"],
            schema=ix.schema,
            group=OrGroup.factory(0.7)
        )

        parsed_query = parser.parse(query_str)
        results = searcher.search(parsed_query, limit=top_k)

        return [
            {
                "id": hit["id"],
                "titulo": hit.get("titulo", ""),
                "score": round(hit.score, 4)
            }
            for hit in results
        ]


# --- Teste de Execução ---
if __name__ == "__main__":
    # 1. Indexa uma vez
    # Para indexar, descomente a função "index_file() e passe o parametro."
    # (Coloque como parametro o path completo do arquivo de recursos.)
    # Exemplo: "/home/user/chatbot/metadados/metadados_brutos/recursos.json"

    # index_file()

    # 2. Faz buscas
    resultados = search("gravida", top_k=5)
    for r in resultados:
        print(r)