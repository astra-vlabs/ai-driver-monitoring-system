import 'package:flutter/material.dart';

import 'api.dart';
import 'settings.dart';
import 'screens/overview_screen.dart';
import 'screens/settings_screen.dart';
import 'theme.dart';

void main() => runApp(const DriverMonitorApp());

class DriverMonitorApp extends StatefulWidget {
  const DriverMonitorApp({super.key});

  @override
  State<DriverMonitorApp> createState() => _DriverMonitorAppState();
}

class _DriverMonitorAppState extends State<DriverMonitorApp> {
  String? _baseUrl;

  @override
  void initState() {
    super.initState();
    Settings.baseUrl().then((url) {
      if (mounted) setState(() => _baseUrl = url);
    });
  }

  Future<void> _openSettings(BuildContext context) async {
    final updated = await Navigator.of(context).push<String>(
      MaterialPageRoute(
        builder: (_) => SettingsScreen(currentBaseUrl: _baseUrl ?? ''),
      ),
    );
    if (updated != null && updated.isNotEmpty) {
      setState(() => _baseUrl = updated);
    }
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Driver Monitor',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(),
      home: Builder(
        builder: (context) {
          final url = _baseUrl;
          if (url == null) {
            return const Scaffold(
              body: Center(
                  child: CircularProgressIndicator(color: AppColors.primary)),
            );
          }
          return OverviewScreen(
            // Rebuild (and re-fetch) whenever the server address changes.
            key: ValueKey(url),
            api: ApiClient(url),
            onOpenSettings: () => _openSettings(context),
          );
        },
      ),
    );
  }
}
