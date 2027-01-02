#include <denise/input.hpp>
#include <algorithm>
#include <regex>

namespace {
    enum class Intent 
    {
        NONE,
        SIT,
        STAND,
        FOLLOW,
        COME,
        LOVE
    };
    struct IntentDescription
    {
        Intent intent;
        std::string_view keywords;
        std::string_view id;
    };

    constexpr std::string_view WAKE_WORD = "denise";

    // Order those from longer first, to shorter, per intent
    constexpr IntentDescription dictionary[] = {
        {Intent::SIT, "sit down", "sit"},
        {Intent::SIT, "sit", "sit"},

        {Intent::STAND, "stand up", "stand"},

        {Intent::FOLLOW, "follow me", "follow"},

        {Intent::COME, "come here", "come"},
        {Intent::COME, "come", "come"},

        {Intent::LOVE, "do you love me", "love"}
    };

    constexpr std::string_view FILLER_CHARS = " \n\r\t";
    constexpr std::string_view PUNCTUATION = ",!?.";
}

static void trim(std::string& text, const std::string_view toTrim)
{
    if (toTrim.empty())
        return;

    // remove pre- and post- string spaces
    // Are there any spaces in there, first?
    size_t start = text.find_first_of(toTrim);
    size_t end = text.find_first_of(toTrim);
    if (start == std::string::npos ||
        end < start)
        return;

    text.erase(text.find_first_of(toTrim), text.find_first_not_of(toTrim));
    text.erase(text.find_last_not_of(toTrim) + 1);
}

static void toLower(std::string& text)
{
    // First, lowercase all
    std::transform(text.begin(), text.end(),
                   text.begin(), [&] (unsigned int c) {
                        return std::tolower(c);
                    });
}

static bool findAndRemoveWakeWord(std::string& text)
{
    std::regex r("\\b" + std::string(WAKE_WORD) + "\\b");
    std::smatch match;

    // Needs to be found first
    if (std::regex_search(text, match, r) && match.position() == 0) 
    {
        // found a match, now trim the text
        text = text.substr(match.str().length());
        return true;
    }
    return false;
}   

static std::optional<IntentDescription> inferIntentFromText(const std::string& text)
{
    std::smatch match;
    // At this point, wake word is removed, just match an intent
    for (const auto& item : dictionary)
    {
        std::regex r("\\b" + std::string(item.keywords) + "\\b");

        if (std::regex_search(text, match, r))
        {
            // found a match for this substring, assign intent
            return item;
        }
    }      
    return std::nullopt;
}

static bool isValidJson(const nlohmann::json& j)
{
    if (j.is_discarded() || !j.is_object())
        return false;  // invalid json

    if (!j.contains("v") || !j.contains("session") ||
        !j.contains("seq"))
        // missing id-related fields
        return false;

    if (!j.contains("text") || !j["text"].is_string())
        // missing text field
        return false;

    return true;
}

static void setError(nlohmann::json& j, const std::string& reason)
{
    j["decision"] = "rejected";
    j["reason"] = reason;
    j["intent"] = nullptr;
}

std::optional<nlohmann::json> interpretUtterance(const std::string& line)
{
    nlohmann::json j = nlohmann::json::parse(line, nullptr, false);
    if (!isValidJson(j))
        // invalid json
        return std::nullopt;

    // Build output
    nlohmann::json jout;
    jout["v"] = j["v"].get<int>();
    jout["session"] = j["session"].get<std::string>();
    jout["seq"] = j["seq"].get<int>();
    jout["dry_run"] = true;
    jout["text"] = ""; 
    jout["phrase"] = ""; // recognized keywords
    jout["start_byte"] = 0;
    jout["end_byte"] = 0;

    std::string text = j["text"].get<std::string>();
    toLower(text); // modifies in-place
    trim(text, FILLER_CHARS); // modified in-place

    if (text.empty())
    {
        setError(jout, "empty");
        return jout;        
    }
    const bool wakeFound = findAndRemoveWakeWord(text);

    if (wakeFound)
    {
        trim(text, PUNCTUATION);
        trim(text, FILLER_CHARS);

        if (text.empty())
        {
            setError(jout, "missing_command");
            return jout;
        }
        const auto intent = inferIntentFromText(text);
        if (intent.has_value())
        {
            jout["intent"] = intent->id;
            jout["decision"] = "matched";
            jout["reason"] = nullptr;
            jout["text"] = text; // text without wake word
            jout["phrase"] = intent->keywords; // recognized keywords
            jout["start_byte"] = 0;
            jout["end_byte"] = intent->keywords.length();
        }
        else
        {
            setError(jout, "unknown_command");
        }
    }
    else
    {
        setError(jout, "missing_wake");
    }

    return jout;
}

