class AuthUser {
  const AuthUser({
    required this.name,
    required this.email,
  });

  final String name;
  final String email;
}

class AuthException implements Exception {
  const AuthException(this.message);

  final String message;

  @override
  String toString() => message;
}

class _StoredAccount {
  const _StoredAccount({
    required this.name,
    required this.email,
    required this.password,
  });

  final String name;
  final String email;
  final String password;
}

/// Simple in-memory authentication service for basic login and registration.
class AuthService {
  AuthService._();

  static final AuthService instance = AuthService._();

  static const String demoEmail = 'demo@example.com';
  static const String demoPassword = 'password123';
  static const String demoName = 'Demo User';

  final Map<String, _StoredAccount> _accounts = {
    demoEmail: const _StoredAccount(
      name: demoName,
      email: demoEmail,
      password: demoPassword,
    ),
  };

  AuthUser? _currentUser;
  AuthUser? get currentUser => _currentUser;

  static String? validateName(String? value) {
    final trimmed = value?.trim() ?? '';
    if (trimmed.isEmpty) {
      return 'Please enter your name';
    }
    if (trimmed.length < 2) {
      return 'Name must be at least 2 characters';
    }
    return null;
  }

  static String? validateEmail(String? value) {
    final trimmed = value?.trim() ?? '';
    if (trimmed.isEmpty) {
      return 'Please enter your email';
    }
    final emailRegex = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');
    if (!emailRegex.hasMatch(trimmed)) {
      return 'Please enter a valid email address';
    }
    return null;
  }

  static String? validatePassword(String? value) {
    final password = value ?? '';
    if (password.isEmpty) {
      return 'Please enter your password';
    }
    if (password.length < 6) {
      return 'Password must be at least 6 characters';
    }
    return null;
  }

  Future<AuthUser> login({
    required String email,
    required String password,
  }) async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
    final normalizedEmail = email.trim().toLowerCase();
    final account = _accounts[normalizedEmail];
    if (account == null || account.password != password) {
      throw const AuthException('Invalid email or password.');
    }
    final user = AuthUser(name: account.name, email: account.email);
    _currentUser = user;
    return user;
  }

  Future<AuthUser> register({
    required String name,
    required String email,
    required String password,
  }) async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
    final normalizedEmail = email.trim().toLowerCase();
    if (_accounts.containsKey(normalizedEmail)) {
      throw const AuthException('An account with this email already exists.');
    }
    final account = _StoredAccount(
      name: name.trim(),
      email: normalizedEmail,
      password: password,
    );
    _accounts[normalizedEmail] = account;
    final user = AuthUser(name: account.name, email: account.email);
    _currentUser = user;
    return user;
  }

  void logout() {
    _currentUser = null;
  }
}
