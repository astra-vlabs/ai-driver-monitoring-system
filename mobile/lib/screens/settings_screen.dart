import 'package:flutter/material.dart';

import '../api.dart';
import '../settings.dart';
import '../theme.dart';

/// Configure the base URL of the on-vehicle dashboard, with a connection test.
class SettingsScreen extends StatefulWidget {
  final String currentBaseUrl;
  const SettingsScreen({super.key, required this.currentBaseUrl});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final TextEditingController _controller;
  String? _testResult;
  bool _testing = false;

  @override
  void initState() {
    super.initState();
    _controller = TextEditingController(text: widget.currentBaseUrl);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _test() async {
    setState(() {
      _testing = true;
      _testResult = null;
    });
    final api = ApiClient(_controller.text);
    final ok = await api.ping();
    api.close();
    if (!mounted) return;
    setState(() {
      _testing = false;
      _testResult = ok ? 'Connected successfully.' : 'Could not reach the server.';
    });
  }

  Future<void> _save() async {
    final url = _controller.text.trim();
    await Settings.setBaseUrl(url);
    if (!mounted) return;
    Navigator.of(context).pop(url);
  }

  @override
  Widget build(BuildContext context) {
    final ok = _testResult == 'Connected successfully.';
    return Scaffold(
      appBar: AppBar(title: const Text('Server settings')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const Text('Dashboard address',
              style: TextStyle(fontWeight: FontWeight.w600, fontSize: 16)),
          const SizedBox(height: 6),
          const Text(
            'The vehicle device\'s Flask web view, e.g. http://192.168.1.50:8080. '
            'Android emulators use http://10.0.2.2:8080 to reach the host.',
            style: TextStyle(color: AppColors.muted, fontSize: 14),
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _controller,
            keyboardType: TextInputType.url,
            autocorrect: false,
            decoration: InputDecoration(
              hintText: 'http://192.168.1.50:8080',
              filled: true,
              fillColor: AppColors.canvas,
              enabledBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(AppRadius.sm),
                borderSide: const BorderSide(color: AppColors.hairline),
              ),
              focusedBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(AppRadius.sm),
                borderSide: const BorderSide(color: AppColors.ink, width: 2),
              ),
            ),
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              OutlinedButton(
                onPressed: _testing ? null : _test,
                style: OutlinedButton.styleFrom(
                  foregroundColor: AppColors.ink,
                  side: const BorderSide(color: AppColors.ink),
                  shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(AppRadius.sm)),
                  padding:
                      const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
                ),
                child: _testing
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2))
                    : const Text('Test connection'),
              ),
              const SizedBox(width: 12),
              if (_testResult != null)
                Expanded(
                  child: Text(
                    _testResult!,
                    style: TextStyle(
                      color: ok ? const Color(0xFF1A7F37) : AppColors.danger,
                      fontSize: 14,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 24),
          SizedBox(
            height: 48,
            child: FilledButton(
              onPressed: _save,
              style: FilledButton.styleFrom(
                backgroundColor: AppColors.primary,
                shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(AppRadius.sm)),
              ),
              child: const Text('Save',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.w500)),
            ),
          ),
        ],
      ),
    );
  }
}
