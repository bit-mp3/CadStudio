#if NETFRAMEWORK
using System;
using System.Collections.Generic;
using System.Web.Script.Serialization;

namespace System.Runtime.CompilerServices
{
    // The WPF tool description is a C# record also on .NET Framework.
    internal static class IsExternalInit { }
}

namespace CadStudio
{
    // The host may already load its own System.Text.Json. Use the framework's
    // built-in serializer for our small, flat messages without an assembly redirect.
    internal enum JsonValueKind { Other, Object, String, Number }

    internal sealed class JsonException : Exception
    {
        internal JsonException(Exception error) : base("Invalid local message", error) { }
    }

    internal static class JsonSerializer
    {
        private static JavaScriptSerializer Serializer() => new()
        {
            MaxJsonLength = 16 * 1024,
            RecursionLimit = 8
        };

        internal static string Serialize(object value) => Serializer().Serialize(value);

        internal static JsonElement Parse(string input)
        {
            try
            {
                // No type resolver or deserialization to application classes.
                return new JsonElement(Serializer().DeserializeObject(input));
            }
            catch (Exception e) when (e is ArgumentException or InvalidOperationException or FormatException or OverflowException)
            {
                throw new JsonException(e);
            }
        }
    }

    internal readonly struct JsonElement
    {
        private readonly object? _value;

        internal JsonElement(object? value) => _value = value;

        internal JsonValueKind ValueKind => _value switch
        {
            IDictionary<string, object> => JsonValueKind.Object,
            string => JsonValueKind.String,
            int or long or double or decimal => JsonValueKind.Number,
            _ => JsonValueKind.Other
        };

        internal bool TryGetProperty(string key, out JsonElement result)
        {
            if (_value is IDictionary<string, object> dict && dict.TryGetValue(key, out var item))
            {
                result = new JsonElement(item);
                return true;
            }
            result = default;
            return false;
        }

        internal JsonElement GetProperty(string key) => TryGetProperty(key, out var result)
            ? result : throw new InvalidOperationException("Не заполнено поле " + key + ".");

        internal JsonElement Clone() => this;

        internal bool TryGetInt32(out int result)
        {
            result = _value is int n ? n : 0;
            return _value is int;
        }

        internal int GetInt32() => _value is int n ? n : throw BadField();
        internal bool GetBoolean() => _value is bool b ? b : throw BadField();
        internal string? GetString() => _value is null or string ? (string?)_value : throw BadField();
        internal double GetDouble() => ValueKind == JsonValueKind.Number ? Convert.ToDouble(_value) : throw BadField();
        private static InvalidOperationException BadField() => new("Проверь данные рамки.");
    }
}
#endif
