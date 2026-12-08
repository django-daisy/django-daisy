# Changelog

## 2.2.1

- Refocused the README and bundled developer guide on Django Daisy’s admin theme and configuration.

## 2.2.0

### Added

- Standard Django `JSONField` values now use a CodeMirror source editor in the
  admin, with formatting and validation feedback. Read-only JSON fields show
  a formatted preview.
- Admin tools support field selection, batch reads, related records, named
  sorting, and grouped reports with multiple metrics. Typed write tools can
  be bound to a registered model. See the [admin tools documentation](https://github.com/django-daisy/django-daisy/blob/v2.2.0/README.md#admin-tools-for-agents).
- The wheel includes a [developer guide](https://github.com/django-daisy/django-daisy/blob/v2.2.0/django_daisy/docs/developer-guide.md)
  covering configuration, fields, templates, dashboard hooks, and search.

### Changed

- Updated the sidebar logos and bundled Font Awesome Free 7.3.1.
- Package metadata now declares the MIT license. GitHub source archives
  include the metadata needed to build with the release tag as the version.

### Upgrading

- Django 4.0 is now the minimum. Projects on Django 3.2 can stay on
  `django-daisy==2.1.0` until they upgrade Django. Python 3.8 remains supported
  with Django 4.2.
- Upgrade with `pip install --upgrade django-daisy`. Run `collectstatic` if
  your deployment collects static assets. No database migrations are required.

[Full diff from 2.1.0](https://github.com/django-daisy/django-daisy/compare/v2.1.0...v2.2.0)
