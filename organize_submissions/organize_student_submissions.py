#!/usr/bin/env python3

from __future__ import annotations

import argparse
import re
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath


INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def parse_name(filename: str):
    parts = filename.split(" - ", 3)
    if len(parts) != 4:
        return None

    student_id, student_name, _, original_filename = parts
    student_name = student_name.strip()
    original_filename = original_filename.strip()

    if not student_name or not original_filename:
        return None

    return student_id.strip(), student_name, original_filename


def safe_folder_name(name: str):
    return INVALID_CHARS.sub("_", name).strip().rstrip(".") or "Unknown Student"


def unique_path(path: Path):
    if not path.exists():
        return path

    counter = 2
    while True:
        candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def copy_contents(source: Path, destination: Path):
    destination.mkdir(parents=True, exist_ok=True)

    for item in source.iterdir():
        target = destination / item.name

        if item.is_dir():
            copy_contents(item, target)
        else:
            shutil.copy2(item, unique_path(target))


def extract_zip(zip_path: Path, student_folder: Path):
    student_folder.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_folder = Path(temp_dir)
        temp_resolved = temp_folder.resolve()

        with zipfile.ZipFile(zip_path) as archive:
            for member in archive.infolist():
                relative = PurePosixPath(member.filename)

                if (
                    not member.filename
                    or relative.is_absolute()
                    or ".." in relative.parts
                    or "__MACOSX" in relative.parts
                ):
                    continue

                target = temp_folder.joinpath(*relative.parts)

                try:
                    target.resolve().relative_to(temp_resolved)
                except ValueError:
                    print(f"Skipped unsafe ZIP entry: {member.filename}")
                    continue

                if member.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue

                target.parent.mkdir(parents=True, exist_ok=True)

                with archive.open(member) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)

        items = [item for item in temp_folder.iterdir() if item.name != "__MACOSX"]

        if len(items) == 1 and items[0].is_dir():
            content_folder = items[0]
        else:
            content_folder = temp_folder

        copy_contents(content_folder, student_folder)


def organize_submissions(input_folder: Path, output_folder: Path):
    input_folder = input_folder.resolve()
    output_folder = output_folder.resolve()

    if not input_folder.is_dir():
        raise NotADirectoryError(f"Input folder does not exist: {input_folder}")

    students_folder = output_folder / "students"
    students_folder.mkdir(parents=True, exist_ok=True)

    processed = 0
    skipped = 0
    extracted = 0
    skipped_files = []

    for source_file in sorted(input_folder.iterdir()):
        if not source_file.is_file():
            continue

        parsed = parse_name(source_file.name)

        if parsed is None:
            skipped += 1
            skipped_files.append(source_file)
            print(f"Skipped: {source_file}")
            continue

        _, student_name, original_filename = parsed
        student_folder = students_folder / safe_folder_name(student_name)
        student_folder.mkdir(parents=True, exist_ok=True)

        if source_file.suffix.lower() == ".zip":
            print(f"Extracting ZIP for {student_name}: {original_filename}")

            try:
                extract_zip(source_file, student_folder)
                extracted += 1
            except zipfile.BadZipFile:
                print(f"Invalid ZIP: {source_file}")
                destination = unique_path(
                    student_folder / Path(original_filename).name
                )
                shutil.copy2(source_file, destination)

            processed += 1
            continue

        destination = unique_path(
            student_folder / Path(original_filename).name
        )

        shutil.copy2(source_file, destination)
        print(f"Copied: {student_name}/{destination.name}")
        processed += 1

    print("\nFinished")
    print(f"Processed: {processed}")
    print(f"ZIP files extracted: {extracted}")
    print(f"Skipped: {skipped}")
    print(f"Students folder: {students_folder}")

    if skipped_files:
        print("\nSkipped files:")
        for file in skipped_files:
            print(f"  - {file}")


def main():
    parser = argparse.ArgumentParser(
        description="Copy LMS submissions into separate student folders."
    )
    parser.add_argument(
        "input_folder",
        type=Path,
        help="Folder containing all downloaded submission files",
    )
    parser.add_argument(
        "output_folder",
        type=Path,
        help="Folder where the students folder will be created",
    )

    args = parser.parse_args()
    organize_submissions(args.input_folder, args.output_folder)


if __name__ == "__main__":
    main()