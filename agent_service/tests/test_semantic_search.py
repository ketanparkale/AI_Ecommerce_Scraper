
import asyncio
import logging

from app.database.redis_client import connect_redis, close_redis
from app.rag.redis_review_store import (
    RedisReviewStore,
    ensure_review_index,
)

PRODUCT_ID = "itm50d29e8a70d42"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    try:
        # Connect to Redis.
        await connect_redis()

        # Create/check the Redis Search index.
        await ensure_review_index()

        review_store = RedisReviewStore()

        # Count reviews without calling the problematic stats() method.
        total_count = await review_store._count_reviews(
            product_id=PRODUCT_ID
        )

        print("\n========== REVIEW COUNT ==========")
        print(f"Product ID: {PRODUCT_ID}")
        print(f"Total stored reviews: {total_count}")

        if total_count == 0:
            print("\nNo reviews found in Redis.")
            return

        # Retrieve all matching stored reviews.
        reviews = await review_store.search(
            product_id=PRODUCT_ID,
            query=None,
            limit=total_count,
        )

        print("\n========== RETRIEVED REVIEWS ==========")
        print(f"Expected reviews : {total_count}")
        print(f"Retrieved reviews: {len(reviews)}")

        for index, review in enumerate(reviews, start=1):
            print(f"\n---------- Review {index} ----------")
            print(f"Review ID : {review.review_id}")
            print(f"Rating    : {review.rating}")
            print(f"Title     : {review.title}")
            print(f"Text      : {review.text}")
            print(f"Date      : {review.fetched_at}")

        print("\n========== FINAL SUMMARY ==========")
        print(f"Total in Redis : {total_count}")
        print(f"Retrieved      : {len(reviews)}")
        print(f"Missing        : {total_count - len(reviews)}")

    except Exception:
        logger.exception("Review retrieval failed.")

    finally:
        await close_redis()


if __name__ == "__main__":
    asyncio.run(main())
