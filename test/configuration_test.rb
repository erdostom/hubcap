require "kamal"
require "kamal/cli/main"
require "minitest/autorun"
require "tmpdir"

class ConfigurationTest < Minitest::Test
  def test_patients_smtp_is_isolated_from_glitchtip_team_email
    original = ENV.to_h
    Dir.mktmpdir do |dir|
      op = File.join(dir, "op")
      File.write(op, <<~'SCRIPT')
        #!/usr/bin/env ruby
        require "json"
        exit if ARGV.first == "--version" || ARGV.first == "account"
        abort unless ARGV.take(3) == %w[item get hubcap]
        fields = ARGV.join(" ").scan(/label=(\w+)/).flatten
        puts JSON.generate(fields.map { |key| {reference: "op://Stryker/hubcap/#{key}", value: "test-#{key}"} })
      SCRIPT
      File.chmod(0o700, op)
      ENV["PATH"] = "#{dir}:#{ENV.fetch("PATH")}"
      ENV["MAILGUN_SMTP_LOGIN"] = "test@example.org"
      ENV["MAILGUN_SMTP_PASSWORD"] = "only-for-uptime"

      config = Kamal::Configuration.create_from(config_file: Pathname("config/deploy.yml"))
      services = config.accessories.to_h { |accessory| [accessory.name, accessory] }
      mail = services.fetch("patients-mail")
      env = mail.env.to_h
      assert_equal "patient-site", env.fetch("UPTIME_PROJECT")
      assert_includes env.fetch("UPTIME_EMAIL").split(",").map(&:strip), "tamas@hey.com"
      assert_equal "true", env.fetch("EMAIL_USE_TLS")
      assert_equal "test@example.org", env.fetch("EMAIL_HOST_USER")
      assert_equal "only-for-uptime", env.fetch("EMAIL_HOST_PASSWORD")
      refute env.key?("EMAIL_URL")
      assert_nil mail.port
      errors = services.fetch("patients-errors")
      assert_nil errors.port
      assert_equal mail.image, errors.image
      assert_includes errors.option_args.join(" "), "--env-file"
      assert_includes errors.option_args.join(" "), "/root/.kamal/apps/hubcap/env/patients-discord.env"
      refute errors.env.to_h.key?("EMAIL_HOST_PASSWORD")
      %w[glitchtip-worker glitchtip-web].each do |name|
        service = services.fetch(name)
        assert_equal service.image, mail.image
        assert_equal "test-GLITCHTIP_EMAIL_URL", service.env.to_h.fetch("EMAIL_URL")
        refute service.env.to_h.key?("EMAIL_HOST_PASSWORD")
      end
    end
  ensure
    ENV.replace(original)
  end
end
