import 'package:shared_preferences/shared_preferences.dart';

/// Persists the base URL of the on-vehicle Flask dashboard.
class Settings {
  static const _key = 'base_url';

  /// Android emulators reach the host machine at 10.0.2.2; change in-app to the
  /// device's LAN IP (e.g. http://192.168.1.50:8080) for a physical phone.
  static const String defaultBaseUrl = 'http://10.0.2.2:8080';

  static Future<String> baseUrl() async {
    final prefs = await SharedPreferences.getInstance();
    final value = prefs.getString(_key);
    return (value == null || value.isEmpty) ? defaultBaseUrl : value;
  }

  static Future<void> setBaseUrl(String url) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_key, url.trim());
  }
}
