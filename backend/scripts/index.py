"""
Vector map from the command line, run in backend/.

    python -m scripts.index              show what an update would do (sends nothing)
    python -m scripts.index --run        documents, notes and web pages
    python -m scripts.index --run --code include code
"""
import argparse
import asyncio

from app.core.deps import get_local_user
from app.db.session import async_session, engine
from app.watchdog import indexer


async def main(args: argparse.Namespace) -> None:
    async with async_session() as db:
        user = await get_local_user(db)
        await db.commit()
    try:
        plan = await indexer.make_plan(user.id, args.code)
    except ValueError as e:
        raise SystemExit(str(e))
    print(f"indexed: {plan.indexed}  new: {len(plan.new)}  changed: {len(plan.changed)}  deleted: {len(plan.deleted)}")
    if args.run:
        task = asyncio.create_task(indexer.run(user.id, args.code))
        while not task.done():
            await asyncio.wait([task], timeout=5)
            p = indexer.progress
            print(f"\r{p.done + p.skipped}/{p.total} files, {p.skipped} skipped", end="", flush=True)
        p = task.result()
        print(f"\n{'Stopped: ' + p.error if p.error else 'Done.'}")
    else:
        print("Nothing was sent. Add --run to update.")
    await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", action="store_true", help="update the vector map (sends text to OpenAI)")
    parser.add_argument("--code", action="store_true", help="include code files")
    try:
        asyncio.run(main(parser.parse_args()))
    except KeyboardInterrupt:
        print("\nStopped. Run again to continue.")
