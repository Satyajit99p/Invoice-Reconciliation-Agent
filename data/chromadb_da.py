import chromadb
import os
from itertools import chain

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ollama import embeddings

class ChromaDB:
    def __init__(self):
        chroma_client = chromadb.CloudClient(
        api_key=os.getenv('CHROMA_API_KEY'),
        tenant=os.getenv('CHROMA_TENANT'),
        database=os.getenv('CHROMA_DATABASE')
        )
        
        self.client = chroma_client

    def add_embeddings(self, collection_name, embeddings, metadatas, documents=None, ids=None):

        collection = self.client.get_or_create_collection(collection_name)
        
        collection.add(
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids or [f"{collection_name}-{i}" for i in range(len(embeddings))],
            **({"documents": documents} if documents else {})
        )
         
    def retrieve(self, collection_name, query, n_results=5):
        collection = self.client.get_collection(collection_name)

        results = collection.query(
            query_texts=query,
            n_results=n_results
        )

        return results

    def hybrid_retrieve(self, collection_name, query, n_results=5, rrf_k=60):
        # Step 1: Get top N docs from ChromaDB dense vector search
        chroma_results = self.retrieve(collection_name, query, n_results=n_results)

        # Flatten and deduplicate across multi-query results
        docs = list(chain.from_iterable(chroma_results["documents"]))
        seen, unique_docs = set(), []
        for doc in docs:
            if doc not in seen:
                seen.add(doc)
                unique_docs.append(doc)

        if not unique_docs:
            return chroma_results

        query_text = " ".join(query)  # Combine query list into a single string for scoring

        # Step 2: BM25 scoring (sparse)
        bm25 = BM25Okapi([d.lower().split() for d in unique_docs])
        bm25_ranks = np.argsort(-bm25.get_scores(query_text.lower().split())).tolist()

        # Step 3: TF-IDF cosine similarity (dense)
        tfidf_matrix = TfidfVectorizer().fit_transform([query_text] + unique_docs)
        tfidf_scores = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:])[0]
        tfidf_ranks = np.argsort(-tfidf_scores).tolist()

        # Step 4: RRF fusion (k=rrf_k)
        rrf: dict = {}
        for rank, idx in enumerate(bm25_ranks):
            rrf[idx] = rrf.get(idx, 0.0) + 1.0 / (rrf_k + rank + 1)
        for rank, idx in enumerate(tfidf_ranks):
            rrf[idx] = rrf.get(idx, 0.0) + 1.0 / (rrf_k + rank + 1)

        # Step 5: Return the single highest-RRF document in same format as retrieve()
        best_idx = max(rrf, key=rrf.get)
        return {
            "documents": [[unique_docs[best_idx]]],
            "metadatas": [[]],
            "ids": [[]],
            "distances": [[0.0]],
        }