import asyncio

from app.database.redis_client import connect_redis, close_redis
from app.rag.redis_review_store import RedisReviewStore, ensure_review_index
from app.services.embedding_service import EmbeddingService


PRODUCT_ID = "itm7eb000dbfd69a"
QUERY = "what fit it has, narrow or regular"


async def main():
    await connect_redis()

    try:
        await ensure_review_index()

        embedding_service = EmbeddingService()
        review_repository = RedisReviewStore()

        query_embedding = await embedding_service.embed_text(QUERY)

        for threshold in [0.55, None]:
            print(f"\n{'=' * 60}")
            print(f"MAX DISTANCE: {threshold}")
            print(f"{'=' * 60}")

            results = await review_repository.search_similar(
                product_id=PRODUCT_ID,
                embedding=query_embedding,
                limit=10,
                max_distance=threshold,
            )

            print(f"Results: {len(results)}")

            for index, result in enumerate(results, start=1):
                review = result.review

                print(f"\n{index}. {review.title}")
                print(f"Text: {review.text}")
                print(f"Distance: {result.score}")

    finally:
        await close_redis()


if __name__ == "__main__":
    asyncio.run(main())