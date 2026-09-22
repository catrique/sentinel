import re

UUID_SEGMENT = re.compile(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-'
    r'[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$'
)
NUMERIC_SEGMENT = re.compile(r'^\d+$')


class RequestPathNormalizer:
    def normalize(self, path: str) -> str:
        segments = path.split('/')
        normalized = [
            ':id'
            if NUMERIC_SEGMENT.fullmatch(segment) or UUID_SEGMENT.fullmatch(segment)
            else segment
            for segment in segments
        ]
        return '/'.join(normalized)
