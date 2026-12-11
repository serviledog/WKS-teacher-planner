"""The school's name and badge, kept once per workspace (both school years) in the main database."""
import base64, hashlib

DEFAULT_SCHOOL = 'Wartburg Kirchdorf School'
MAX_BADGE_BYTES = 2_000_000
# Pictures only: no SVG, because a drawing file can carry scripts.
IMAGE_TYPES = ((b'\x89PNG\r\n\x1a\n', 'image/png'), (b'\xff\xd8\xff', 'image/jpeg'),
               (b'GIF87a', 'image/gif'), (b'GIF89a', 'image/gif'))


def create(c):
    c.execute('CREATE TABLE IF NOT EXISTS main.school(id INTEGER PRIMARY KEY, name TEXT NOT NULL, badge BLOB, badge_type TEXT)')


def read(c):
    """{'name', 'badge' (bytes or None), 'type'} with the default name when nothing is saved."""
    row = c.execute('SELECT name, badge, badge_type FROM main.school WHERE id=1').fetchone()
    if not row:
        return {'name': DEFAULT_SCHOOL, 'badge': None, 'type': ''}
    return {'name': row[0] or DEFAULT_SCHOOL, 'badge': row[1], 'type': row[2] or ''}


def version(badge):
    """A short tag that changes with the picture, so the browser shows a new badge at once."""
    return hashlib.sha256(badge).hexdigest()[:12] if badge else ''


def check_name(value):
    if not isinstance(value, str):
        raise ValueError('Enter the name of your school.')
    value = ' '.join(value.split())
    if not value or len(value) > 100:
        raise ValueError('Enter a school name of up to 100 characters.')
    return value


def image_type(data):
    kind = next((mime for magic, mime in IMAGE_TYPES if data.startswith(magic)), None)
    if not kind and data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        kind = 'image/webp'
    if not kind:
        raise ValueError('Choose a PNG, JPEG, GIF or WebP picture of the school badge.')
    return kind


def decode_badge(text):
    if not isinstance(text, str) or len(text) > 4 * MAX_BADGE_BYTES // 3 + 8:
        raise ValueError('Choose a badge picture smaller than 2 MB.')
    try:
        data = base64.b64decode(text.split(',', 1)[-1], validate=True)
    except ValueError as error:
        raise ValueError('The badge picture could not be read.') from error
    if not data or len(data) > MAX_BADGE_BYTES:
        raise ValueError('Choose a badge picture smaller than 2 MB.')
    return data, image_type(data)


def save(c, record):
    """record: name (text), and badge: base64 picture to replace, None to remove, absent to keep."""
    current = read(c)
    name = check_name(record.get('name', current['name']))
    badge, kind = current['badge'], current['type']
    if 'badge' in record:
        badge, kind = decode_badge(record['badge']) if record['badge'] is not None else (None, '')
    c.execute('INSERT OR REPLACE INTO main.school VALUES (1,?,?,?)', (name, badge, kind))
    return {'name': name, 'badge': badge, 'type': kind}


def pack(c):
    info = read(c)
    return {'name': info['name'], 'badge': base64.b64encode(info['badge']).decode() if info['badge'] else None}


def check_packed(packed):
    if packed is None:
        return
    if not isinstance(packed, dict):
        raise ValueError('The school details in the backup are not valid.')
    check_name(packed.get('name', DEFAULT_SCHOOL))
    if packed.get('badge') is not None:
        decode_badge(packed['badge'])


def restore(c, packed):
    """Backups made before the school setting existed have no school entry: keep what is saved."""
    if packed is None:
        return
    check_packed(packed)
    save(c, {'name': packed.get('name', DEFAULT_SCHOOL), 'badge': packed.get('badge')})
