#include <gtest/gtest.h>
#include <nlohmann/json.hpp>
#include <string>

#include <denise/input.hpp>

using nlohmann::json;

const static std::string sit_input_jsonl = R"json({"v":1,
                                                "session":"0123456789abcdef0123456789abcdef",
                                                "seq":1,"mode":"en","text":"Denise, sit down.",
                                                "start":0,"end":38400,"capped":false,
                                                "model":"large-v3-turbo-fp16",
                                                "detector":"rms","rms_dbfs":-30.1,"peak_dbfs":-24.08,"decode_ms":403.5,"gaps":0,"dropped":0})json";

const static std::string spaces_sit_input_jsonl = R"json({"v":1,
                                                "session":"0123456789abcdef0123456789abcdef",
                                                "seq":1,"mode":"en","text":"  Denise, sit down. ",
                                                "start":0,"end":38400,"capped":false,
                                                "model":"large-v3-turbo-fp16",
                                                "detector":"rms","rms_dbfs":-30.1,"peak_dbfs":-24.08,"decode_ms":403.5,"gaps":0,"dropped":0})json";

const static std::string bogus_sit_input_jsonl = R"json({"v":1,
                                                "session":"0123456789abcdef0123456789abcdef",
                                                "seq":1,"mode":"en","text":"Denise, unsit down.",
                                                "start":0,"end":38400,"capped":false,
                                                "model":"large-v3-turbo-fp16",
                                                "detector":"rms","rms_dbfs":-30.1,"peak_dbfs":-24.08,"decode_ms":403.5,"gaps":0,"dropped":0})json";


const static std::string sit_output_jsonl = R"json({"v":1,
                                                    "session":"0123456789abcdef0123456789abcdef",
                                                    "seq":1,"dry_run":true,
                                                    "decision":"matched",
                                                    "intent":"sit","reason":null,"text":"sit down","phrase":"sit down",
                                                    "start_byte":0,"end_byte":8})json";

const static std::string wrong_intent_jsonl = R"json({"v":1,
                                                      "session":"0123456789abcdef0123456789abcdef",
                                                      "seq":1,"dry_run":true,
                                                      "decision":"rejected","intent":null,
                                                      "reason":"unknown_command","text":"","phrase":"",
                                                      "start_byte":0,"end_byte":0})json";

namespace {
    // Exercise the private trim and matching helpers through the public API.
    // Keep the event valid so only the transcript changes between cases.
    void expectDecision(const std::string& text, const json& expected)
    {
        SCOPED_TRACE(json(text).dump());
        auto event = json::parse(sit_input_jsonl);
        event["text"] = text;

        const auto actual = interpretUtterance(event.dump());
        ASSERT_TRUE(actual.has_value());
        EXPECT_EQ(expected, *actual);
    }

    void expectRejection(const std::string& text, const std::string& reason)
    {
        auto expected = json::parse(wrong_intent_jsonl);
        expected["reason"] = reason;
        expectDecision(text, expected);
    }
}

TEST(InputTests, JsonlSitIntentTest)
{
    std::optional<nlohmann::json> jout = interpretUtterance(sit_input_jsonl);
    nlohmann::json j_match = nlohmann::json::parse(sit_output_jsonl, nullptr, false);

    ASSERT_EQ(j_match, jout);
}

TEST(InputTests, JsonlRegexMatchingWrongIntent)
{
    // Tests the regex matching on the intent (i.e. unsit shouldn't be matching sit)
    nlohmann::json j_match = nlohmann::json::parse(wrong_intent_jsonl, nullptr, false);
    std::optional<nlohmann::json> jout = interpretUtterance(bogus_sit_input_jsonl);

    ASSERT_EQ(j_match, jout);
}

TEST(InputTests, TrimValidIntent)
{
    nlohmann::json j_match = nlohmann::json::parse(sit_output_jsonl, nullptr, false);
    std::optional<nlohmann::json> jout = interpretUtterance(spaces_sit_input_jsonl);

    ASSERT_EQ(j_match, jout);
}

TEST(TrimTests, LeadingWhitespace)
{
    expectDecision(" \t\r\nDenise, sit down.", json::parse(sit_output_jsonl));
}

TEST(TrimTests, TrailingWhitespace)
{
    expectDecision("Denise, sit down. \t\r\n", json::parse(sit_output_jsonl));
}

TEST(TrimTests, PreservesMultiwordCommand)
{
    auto expected = json::parse(sit_output_jsonl);
    expected["intent"] = "stand";
    expected["phrase"] = "stand up";
    expected["text"] = "stand up";
    expectDecision("\t DENISE, stand up! \r\n", expected);
}

TEST(TrimTests, NoWhitespaceAnywhere)
{
    auto expected = json::parse(sit_output_jsonl);
    expected["intent"] = "sit";
    expected["phrase"] = expected["text"] = "sit";
    expected["end_byte"] = 3;
    expectDecision("Denise,sit.", expected);
}

TEST(TrimTests, EmptyTranscript)
{
    expectRejection("", "empty");
}

TEST(TrimTests, WhitespaceOnly)
{
    expectRejection(" \t\r\n ", "empty");
}

TEST(WakeTests, MissingName)
{
    expectRejection("  Sit down.  ", "missing_wake");
}

TEST(WakeTests, NameInsideLongerWord)
{
    expectRejection("Denisette, sit down.", "missing_wake");
}

TEST(WakeTests, NameAppearsTooLate)
{
    expectRejection("  I told Denise to sit down.", "missing_wake");
}

TEST(WakeTests, NameAlone)
{
    expectRejection("Denise.", "missing_command");
}

TEST(WakeTests, OnlyWhitespaceAfterName)
{
    expectRejection("Denise \t  ", "missing_command");
}

TEST(CommandTests, UnknownCommand)
{
    expectRejection("Denise, open the window.", "unknown_command");
}

TEST(CommandTests, NegatedCommand)
{
    expectRejection("Denise, don't sit down.", "unknown_command");
}

TEST(CommandTests, MultipleCommands)
{
    expectRejection("Denise, sit down and stand up.", "unknown_command");
}

TEST(CommandTests, Question)
{
    auto expected = json::parse(sit_output_jsonl);
    expected["intent"] = "sit";
    expected["phrase"] = "sit down";
    expected["text"] = "sit down?";
    expectDecision("Denise, sit down?", expected);
}

TEST(CommandTests, ExtraWordsAfterValidCommand)
{
    auto expected = json::parse(sit_output_jsonl);
    expected["intent"] = "stand";
    expected["phrase"] = "stand up";
    expected["text"] = "stand up slowly";
    expectDecision("Denise, stand up slowly.", expected);
}
