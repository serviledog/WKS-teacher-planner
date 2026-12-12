"""Import choices shared by all workbook datasets."""

from hashlib import sha256
import json


def receipt_for(blob, context):
    payload = json.dumps(context, ensure_ascii=False, sort_keys=True).encode('utf-8')
    return sha256(sha256(blob).digest() + payload).hexdigest()


def supplied_values(before, incoming, action):
    if action == 'Merge':
        return {key: value for key, value in incoming.items()
                if before.get(key) in (None, '') and value != ''}
    return incoming


class Review:
    def __init__(self, decisions):
        if decisions is not None and (not isinstance(decisions, dict) or len(decisions) > 4000):
            raise ValueError('Choose an import action for each row in the preview.')
        self.decisions = decisions
        self.rows = []
        self.unchanged = 0
        self.context = []
        self.seen = set()

    def row(self, number, title, before, overwrite, merge, columns, detail='', **metadata):
        differences = [{'field': label, 'saved': before.get(key), 'incoming': overwrite.get(key),
                        'merged': merge.get(key) if merge is not None else None}
                       for key, label in columns if key != 'id' and before.get(key, '') != overwrite.get(key, '')]
        if not differences:
            self.unchanged += 1
            return 'Skip'
        self.context.append((number, dict(before), overwrite, merge, metadata))
        available = ['Skip', 'Merge', 'Overwrite'] if before else ['Skip', 'Add']
        merge_changes = bool(before and any(before.get(key, '') != merge.get(key, '') for key, _ in columns))
        proposed = 'Skip' if before else 'Add'  # saved work is only changed when the teacher chooses Merge or Overwrite
        if self.decisions is None:
            selected = 'Overwrite' if before else 'Add'
        else:
            selected = self.selection(number, available)
        changed = selected in ('Add', 'Overwrite') or selected == 'Merge' and merge_changes
        self.rows.append(dict(row=number, title=title, action=selected if self.decisions is not None else 'Update' if before else 'Add',
                              detail=detail, match=(before.get('title') or before.get('name') or before.get('id') or title) if before else '',
                              default=proposed, choices=available, fields=differences, changed=changed, **metadata))
        return selected

    def selection(self, number, available):
        key = str(number)
        selected = self.decisions.get(key)
        if selected not in available:
            raise ValueError(f'Choose an available action for row {number}.')
        self.seen.add(key)
        return selected

    def skip(self, number, title, reason, matches=()):
        if self.decisions is not None:
            self.selection(number, ['Skip'])
        self.context.append((number, reason, matches))
        self.rows.append(dict(row=number, title=title, detail=reason, action='Skip',
                              default='Skip', choices=['Skip'], fields=[], changed=False))

    def confirm(self, blob, scope, confirmation, errors):
        receipt = receipt_for(blob, [scope, self.context])
        if confirmation is not None and (errors or not self.rows or confirmation != receipt
                                         or self.decisions is not None and self.seen != self.decisions.keys()):
            raise ValueError('The workbook, selected actions or planner changed. Preview the import again.')
        return receipt if self.rows and not errors else ''
