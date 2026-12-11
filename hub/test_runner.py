from django.conf import settings
from django.test.runner import DiscoverRunner


class LaboratoryTestRunner(DiscoverRunner):
    def build_suite(self, test_labels=None, **kwargs):
        if not test_labels:
            test_labels = ['hub'] + [
                f'lab{i}.tests' for i in range(1, settings.LAB_LEVEL + 1)
            ]
        return super().build_suite(test_labels, **kwargs)
