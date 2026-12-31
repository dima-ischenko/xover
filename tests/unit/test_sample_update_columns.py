from unittest.mock import Mock

import pandas as pd
import pytest

from xoverrr.constants import CHECK_SUCCESS
from xoverrr.core import DataQualityChecker
from xoverrr.models import DataReference, ObjectType


@pytest.mark.parametrize(
    'setting, source_col, target_col',
    [
        ('updated_at', 'updated_at', 'updated_at'),
        (('edited_at', None), 'edited_at', None),
        ((None, 'loaded_at'), None, 'loaded_at'),
        (('edited_at', 'loaded_at'), 'edited_at', 'loaded_at'),
        (None, None, None),
        ((None, None), None, None),
    ],
)
def test_sample_update_columns(setting, source_col, target_col) -> None:
    engine = Mock()
    engine.dialect.name = 'postgresql'
    checker = DataQualityChecker(engine, engine)
    checker._get_object_type = Mock(return_value=ObjectType.TABLE)
    checker._get_metadata_cols = Mock(
        return_value=pd.DataFrame(
            {'column_name': ['id', 'amount'], 'data_type': ['integer', 'integer']}
        )
    )
    queries = {}

    def read(side, query, params, adapter, columns_meta) -> pd.DataFrame:
        queries[side] = query
        data = pd.DataFrame({'id': [1, 2, 3], 'amount': [10, 20, 30]})
        if 'xrecently_changed' in query:
            data['xrecently_changed'] = (
                ['y', None, None] if side == 'source' else [None, 'y', None]
            )
        return data

    checker._run_converted = read
    result = checker.check_samples(
        DataReference('orders', 'src'),
        DataReference('orders', 'dst'),
        custom_primary_key=['id'],
        update_column=setting,
    )
    for side, column in [('source', source_col), ('target', target_col)]:
        if column:
            assert f'case when {column} >' in queries[side]
        else:
            assert 'xrecently_changed' not in queries[side]
    assert result.status == CHECK_SUCCESS, result.report
    expected = 3 - bool(source_col) - bool(target_col)
    assert result.stats.total_source_rows == result.stats.total_target_rows == expected


@pytest.mark.parametrize('setting', [('edited_at',), ('a', 'b', 'c'), (1, None)])
def test_invalid_update_column_pair(setting) -> None:
    engine = Mock()
    engine.dialect.name = 'postgresql'
    checker = DataQualityChecker(engine, engine)
    with pytest.raises(ValueError, match='update_column'):
        checker.check_samples(
            DataReference('orders', 'src'),
            DataReference('orders', 'dst'),
            update_column=setting,
        )
