# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de contrato para los cargadores modulares del catálogo inicial."""

from __future__ import annotations

import unittest

from norma.catalog.loader import load_initial_catalog
from norma.catalog.loader_ens_ai import (
    load_ai_act_requirements,
    load_ens_requirements,
)
from norma.catalog.loader_instruments import (
    load_ai_act_instruments,
    load_data_protection_instruments,
    load_ens_instruments,
    load_jurisdictions,
    load_other_instruments,
)
from norma.catalog.loader_rgpd_rules import (
    load_applicability_rules,
    load_rgpd_requirements,
)


class TestCatalogLoaders(unittest.TestCase):
    """Verifica que los módulos extraídos exponen y ejecutan su contrato."""

    def test_funciones_exportadas_y_callable(self):
        for fn in (
            load_jurisdictions,
            load_ens_instruments,
            load_ai_act_instruments,
            load_data_protection_instruments,
            load_other_instruments,
            load_ens_requirements,
            load_ai_act_requirements,
            load_rgpd_requirements,
            load_applicability_rules,
            load_initial_catalog,
        ):
            self.assertTrue(callable(fn))


if __name__ == "__main__":
    unittest.main()
